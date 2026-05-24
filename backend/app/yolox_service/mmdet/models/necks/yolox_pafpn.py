# Copyright (c) OpenMMLab. All rights reserved.
import math

import torch
import torch.nn as nn
import torch.nn.functional as F
from mmcv.cnn import ConvModule, DepthwiseSeparableConvModule
from mmengine.model import BaseModule

from mmdet.registry import MODELS
from ..layers import CSPLayer


class ASFF(nn.Module):
    def __init__(self, level, in_channels=[40, 112, 320], out_channels=128):
        super().__init__()
        self.level = level
        self.out_channels = out_channels

        # 通道压缩模块
        self.compress = nn.ModuleList([
            ConvModule(in_c, out_channels, 1)
            for in_c in in_channels
        ])

        # 自适应权重生成
        self.weight = nn.Sequential(
            ConvModule(out_channels * 3, out_channels // 4, 1, act_cfg=None),
            ConvModule(out_channels // 4, 3, 1, act_cfg=None)
        )

    def forward(self, x0, x1, x2):
        # 通道压缩
        x0 = self.compress[0](x0)  # [8,40,80,80]->[8,128,80,80]
        x1 = self.compress[1](x1)  # [8,112,40,40]->[8,128,40,40]
        x2 = self.compress[2](x2)  # [8,320,20,20]->[8,128,20,20]

        # 特征图尺寸对齐
        if self.level == 0:
            x1 = F.interpolate(x1, scale_factor=2, mode='nearest')
            x2 = F.interpolate(x2, scale_factor=4, mode='nearest')
        elif self.level == 1:
            x0 = F.interpolate(x0, scale_factor=0.5, mode='nearest')
            x2 = F.interpolate(x2, scale_factor=2, mode='nearest')
        else:
            x0 = F.interpolate(x0, scale_factor=0.25, mode='nearest')
            x1 = F.interpolate(x1, scale_factor=0.5, mode='nearest')

        # 生成空间注意力权重
        weights = F.softmax(self.weight(torch.cat([x0, x1, x2], dim=1)), dim=1)

        # 加权融合
        return x0 * weights[:, 0:1] + x1 * weights[:, 1:2] + x2 * weights[:, 2:3]

@MODELS.register_module()
class YOLOXPAFPN(BaseModule):
    """Path Aggregation Network used in YOLOX.

    Args:
        in_channels (List[int]): Number of input channels per scale.
        out_channels (int): Number of output channels (used at each scale)
        num_csp_blocks (int): Number of bottlenecks in CSPLayer. Default: 3
        use_depthwise (bool): Whether to depthwise separable convolution in
            blocks. Default: False
        upsample_cfg (dict): Config dict for interpolate layer.
            Default: `dict(scale_factor=2, mode='nearest')`
        conv_cfg (dict, optional): Config dict for convolution layer.
            Default: None, which means using conv2d.
        norm_cfg (dict): Config dict for normalization layer.
            Default: dict(type='BN')
        act_cfg (dict): Config dict for activation layer.
            Default: dict(type='Swish')
        init_cfg (dict or list[dict], optional): Initialization config dict.
            Default: None.
    """

    def __init__(self,
                 in_channels,
                 out_channels,
                 num_csp_blocks=3,
                 use_depthwise=False,
                 upsample_cfg=dict(scale_factor=2, mode='nearest'),
                 conv_cfg=None,
                 norm_cfg=dict(type='BN', momentum=0.03, eps=0.001),
                 act_cfg=dict(type='Swish'),
                 init_cfg=dict(
                     type='Kaiming',
                     layer='Conv2d',
                     a=math.sqrt(5),
                     distribution='uniform',
                     mode='fan_in',
                     nonlinearity='leaky_relu')):
        super(YOLOXPAFPN, self).__init__(init_cfg)
        self.in_channels = in_channels
        self.out_channels = out_channels

        conv = DepthwiseSeparableConvModule if use_depthwise else ConvModule

        # build top-down blocks
        self.upsample = nn.Upsample(**upsample_cfg)
        self.reduce_layers = nn.ModuleList()
        self.top_down_blocks = nn.ModuleList()
        for idx in range(len(in_channels) - 1, 0, -1):
            self.reduce_layers.append(
                ConvModule(
                    in_channels[idx],
                    in_channels[idx - 1],
                    1,
                    conv_cfg=conv_cfg,
                    norm_cfg=norm_cfg,
                    act_cfg=act_cfg))
            self.top_down_blocks.append(
                CSPLayer(
                    in_channels[idx - 1] * 2,
                    in_channels[idx - 1],
                    num_blocks=num_csp_blocks,
                    add_identity=False,
                    use_depthwise=use_depthwise,
                    conv_cfg=conv_cfg,
                    norm_cfg=norm_cfg,
                    act_cfg=act_cfg))

        # build bottom-up blocks
        self.downsamples = nn.ModuleList()
        self.bottom_up_blocks = nn.ModuleList()
        for idx in range(len(in_channels) - 1):
            self.downsamples.append(
                conv(
                    in_channels[idx],
                    in_channels[idx],
                    3,
                    stride=2,
                    padding=1,
                    conv_cfg=conv_cfg,
                    norm_cfg=norm_cfg,
                    act_cfg=act_cfg))
            self.bottom_up_blocks.append(
                CSPLayer(
                    in_channels[idx] * 2,
                    in_channels[idx + 1],
                    num_blocks=num_csp_blocks,
                    add_identity=False,
                    use_depthwise=use_depthwise,
                    conv_cfg=conv_cfg,
                    norm_cfg=norm_cfg,
                    act_cfg=act_cfg))

        self.out_convs = nn.ModuleList()
        for i in range(len(in_channels)):
            self.out_convs.append(
                ConvModule(
                    in_channels[i],
                    out_channels,
                    1,
                    conv_cfg=conv_cfg,
                    norm_cfg=norm_cfg,
                    act_cfg=act_cfg))


        self.asff_blocks = nn.ModuleList([
            ASFF(level=i) for i in range(3)
        ])



    def forward(self, inputs):
        """
        Args:
            inputs (tuple[Tensor]): input features.

        Returns:
            tuple[Tensor]: YOLOXPAFPN features.
        """
        assert len(inputs) == len(self.in_channels)

        # top-down path
        inner_outs = [inputs[-1]]
        for idx in range(len(self.in_channels) - 1, 0, -1):
            feat_heigh = inner_outs[0]
            feat_low = inputs[idx - 1]
            feat_heigh = self.reduce_layers[len(self.in_channels) - 1 - idx](
                feat_heigh)
            inner_outs[0] = feat_heigh

            upsample_feat = self.upsample(feat_heigh)

            inner_out = self.top_down_blocks[len(self.in_channels) - 1 - idx](
                torch.cat([upsample_feat, feat_low], 1))
            inner_outs.insert(0, inner_out)

        # bottom-up path
        outs = [inner_outs[0]]
        for idx in range(len(self.in_channels) - 1):
            feat_low = outs[-1]
            feat_height = inner_outs[idx + 1]
            downsample_feat = self.downsamples[idx](feat_low)
            out = self.bottom_up_blocks[idx](
                torch.cat([downsample_feat, feat_height], 1))
            outs.append(out)

# outs[0].shape
# torch.Size([8, 40, 80, 80])
# outs[1].shape
# torch.Size([8, 112, 40, 40])
# outs[2].shape
# torch.Size([8, 320, 20, 20])


        # ASFF融合层
        if  len(outs) >= 3:
            p3, p4, p5 = outs[-3], outs[-2], outs[-1]
            fused = [
                self.asff_blocks[0](p3, p4, p5),
                self.asff_blocks[1](p3, p4, p5),
                self.asff_blocks[2](p3, p4, p5)
            ]
            outs[-3:] = fused


        # out convs
        # for idx, conv in enumerate(self.out_convs):
        #     outs[idx] = conv(outs[idx])

        return tuple(outs)

# outs[0].shape
# torch.Size([8, 128, 80, 80])
# outs[1].shape
# torch.Size([8, 128, 40, 40])
# outs[2].shape
# torch.Size([8, 128, 20, 20])