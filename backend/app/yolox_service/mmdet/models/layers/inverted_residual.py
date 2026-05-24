# Copyright (c) OpenMMLab. All rights reserved.
import torch
import torch.nn as nn
import torch.utils.checkpoint as cp
from mmcv.cnn import ConvModule
from mmcv.cnn.bricks import DropPath
from mmengine.model import BaseModule

from .se_layer import SELayer

from mmdet.utils import MultiConfig, OptConfigType, OptMultiConfig

class SpatialAttention(nn.Module):
    """轻量级空间注意力模块"""

    def __init__(self, in_channels, reduction_ratio=4, use_conv=True, act_cfg=dict(type='ReLU')):
        super().__init__()
        self.channel_attention = nn.Sequential(
            nn.AdaptiveAvgPool2d(1),
            ConvModule(
                in_channels=in_channels,
                out_channels=max(in_channels // reduction_ratio, 4),
                kernel_size=1,
                act_cfg=act_cfg),
            ConvModule(
                in_channels=max(in_channels // reduction_ratio, 4),
                out_channels=in_channels,
                kernel_size=1,
                act_cfg=None))

        self.spatial_attention = nn.Sequential(
            ConvModule(
                in_channels=2,
                out_channels=1,
                kernel_size=3 if use_conv else 1,
                padding=1 if use_conv else 0,
                act_cfg=dict(type='Sigmoid')))

    def forward(self, x):
        # 通道注意力
        ca = self.channel_attention(x)

        # 空间注意力
        avg_out = torch.mean(x, dim=1, keepdim=True)
        max_out, _ = torch.max(x, dim=1, keepdim=True)
        sa = torch.cat([avg_out, max_out], dim=1)
        sa = self.spatial_attention(sa)

        return x * ca * sa


class SpatialAttention1(BaseModule):
    """Spatial Attention Module.

    Args:
        channels (int): The input channels of the feature map.
        kernel_size (int): Conv kernel size for spatial attention. Defaults to 7.
        conv_cfg (Optional[Dict]): Config dict for convolution layer.
            Defaults to None.
        act_cfg (Union[Dict, Tuple[Dict, Dict]]): Config dict for activation layer.
            Defaults to (dict(type='Sigmoid'),).
        init_cfg (Optional[Union[Dict, List[Dict]]]): Initialization config dict.
            Defaults to None.
    """

    def __init__(self,
                 channels: int,
                 kernel_size: int = 7,
                 conv_cfg: OptConfigType = None,
                 act_cfg: MultiConfig = (dict(type='ReLU'),
                                         dict(type='Sigmoid')),
                 init_cfg: OptMultiConfig = None):
        super().__init__(init_cfg=init_cfg)
        if isinstance(act_cfg, dict):
            act_cfg = (act_cfg,)

        self.channel_reduce = ConvModule(
            in_channels=channels,
            out_channels=1,
            kernel_size=1,
            stride=1,
            conv_cfg=conv_cfg,
            act_cfg=None)

        self.spatial_conv = ConvModule(
            in_channels=2,  # max and avg pooled features
            out_channels=1,
            kernel_size=kernel_size,
            stride=1,
            padding=kernel_size // 2,
            conv_cfg=conv_cfg,
            act_cfg=act_cfg[0])

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Forward function for SpatialAttention."""
        # Channel reduction
        channel_compressed = self.channel_reduce(x)

        # Spatial attention
        avg_out = torch.mean(channel_compressed, dim=1, keepdim=True)
        max_out, _ = torch.max(channel_compressed, dim=1, keepdim=True)
        spatial_feat = torch.cat([avg_out, max_out], dim=1)
        spatial_att = self.spatial_conv(spatial_feat)

        return x * spatial_att



class InvertedResidual(BaseModule):
    """Inverted Residual Block.

    Args:
        in_channels (int): The input channels of this Module.
        out_channels (int): The output channels of this Module.
        mid_channels (int): The input channels of the depthwise convolution.
        kernel_size (int): The kernel size of the depthwise convolution.
            Default: 3.
        stride (int): The stride of the depthwise convolution. Default: 1.
        se_cfg (dict): Config dict for se layer. Default: None, which means no
            se layer.
        with_expand_conv (bool): Use expand conv or not. If set False,
            mid_channels must be the same with in_channels.
            Default: True.
        conv_cfg (dict): Config dict for convolution layer. Default: None,
            which means using conv2d.
        norm_cfg (dict): Config dict for normalization layer.
            Default: dict(type='BN').
        act_cfg (dict): Config dict for activation layer.
            Default: dict(type='ReLU').
        drop_path_rate (float): stochastic depth rate. Defaults to 0.
        with_cp (bool): Use checkpoint or not. Using checkpoint will save some
            memory while slowing down the training speed. Default: False.
        init_cfg (dict or list[dict], optional): Initialization config dict.
            Default: None

    Returns:
        Tensor: The output tensor.
    """

    def __init__(self,
                 in_channels,
                 out_channels,
                 mid_channels,
                 kernel_size=3,
                 stride=1,
                 se_cfg=None,
                 with_expand_conv=True,
                 conv_cfg=None,
                 norm_cfg=dict(type='BN'),
                 act_cfg=dict(type='ReLU'),
                 drop_path_rate=0.,
                 with_cp=False,
                 init_cfg=None):
        super(InvertedResidual, self).__init__(init_cfg)
        self.with_res_shortcut = (stride == 1 and in_channels == out_channels)
        assert stride in [1, 2], f'stride must in [1, 2]. ' \
            f'But received {stride}.'
        self.with_cp = with_cp
        self.drop_path = DropPath(
            drop_path_rate) if drop_path_rate > 0 else nn.Identity()
        self.with_se = se_cfg is not None
        self.with_expand_conv = with_expand_conv

        if self.with_se:
            assert isinstance(se_cfg, dict)
        if not self.with_expand_conv:
            assert mid_channels == in_channels

        if self.with_expand_conv:
            self.expand_conv = ConvModule(
                in_channels=in_channels,
                out_channels=mid_channels,
                kernel_size=1,
                stride=1,
                padding=0,
                conv_cfg=conv_cfg,
                norm_cfg=norm_cfg,
                act_cfg=act_cfg)
        self.depthwise_conv = ConvModule(
            in_channels=mid_channels,
            out_channels=mid_channels,
            kernel_size=kernel_size,
            stride=stride,
            padding=kernel_size // 2,
            groups=mid_channels,
            conv_cfg=conv_cfg,
            norm_cfg=norm_cfg,
            act_cfg=act_cfg)

        # 添加空间注意力模块
        # sa_cfg = dict(
        #     reduction_ratio=4,
        #     use_conv=True,
        #     act_cfg=dict(type='ReLU'))
        #
        # self.sa = SpatialAttention(
        #     in_channels=mid_channels,
        #     reduction_ratio=sa_cfg.get('reduction_ratio', 4),
        #     use_conv=sa_cfg.get('use_conv', True),
        #     act_cfg=sa_cfg.get('act_cfg', dict(type='ReLU')))


        if self.with_se:
            self.se = SELayer(**se_cfg)

        self.linear_conv = ConvModule(
            in_channels=mid_channels,
            out_channels=out_channels,
            kernel_size=1,
            stride=1,
            padding=0,
            conv_cfg=conv_cfg,
            norm_cfg=norm_cfg,
            act_cfg=None)

    def forward(self, x):

        def _inner_forward(x):
            out = x

            if self.with_expand_conv:
                out = self.expand_conv(out)

            out = self.depthwise_conv(out)


            # 应用空间注意力
            # out = self.sa(out)


            if self.with_se:
                out = self.se(out)

            out = self.linear_conv(out)

            if self.with_res_shortcut:
                return x + self.drop_path(out)
            else:
                return out

        if self.with_cp and x.requires_grad:
            out = cp.checkpoint(_inner_forward, x)
        else:
            out = _inner_forward(x)

        return out
