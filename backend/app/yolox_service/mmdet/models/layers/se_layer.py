# Copyright (c) OpenMMLab. All rights reserved.
import torch
import torch.nn as nn
from mmcv.cnn import ConvModule
from mmengine.model import BaseModule
from mmengine.utils import digit_version, is_tuple_of
from torch import Tensor

from mmdet.utils import MultiConfig, OptConfigType, OptMultiConfig


class SELayer(BaseModule):
    """轻量级Squeeze-and-Excitation Module.

    Args:
        channels (int): The input (and output) channels of the SE layer.
        ratio (int): Squeeze ratio in SELayer, the intermediate channel will be
            ``int(channels/ratio)``. Defaults to 16.
        conv_cfg (None or dict): Config dict for convolution layer.
            Defaults to None, which means using conv2d.
        act_cfg (dict or Sequence[dict]): Config dict for activation layer.
            If act_cfg is a dict, two activation layers will be configurated
            by this dict. If act_cfg is a sequence of dicts, the first
            activation layer will be configurated by the first dict and the
            second activation layer will be configurated by the second dict.
            Defaults to (dict(type='ReLU'), dict(type='Sigmoid'))
        init_cfg (dict or list[dict], optional): Initialization config dict.
            Defaults to None
    """

    def __init__(self,
                 channels: int,
                 ratio: int = 16,
                 conv_cfg: OptConfigType = None,
                 act_cfg: MultiConfig = (dict(type='ReLU'),
                                         dict(type='Sigmoid')),
                 init_cfg: OptMultiConfig = None) -> None:
        super().__init__(init_cfg=init_cfg)
        if isinstance(act_cfg, dict):
            act_cfg = (act_cfg, act_cfg)
        assert len(act_cfg) == 2
        assert is_tuple_of(act_cfg, dict)

        # 1. 基础SE模块 - 保持原有结构
        self.global_avgpool = nn.AdaptiveAvgPool2d(1)
        self.conv1 = ConvModule(
            in_channels=channels,
            out_channels=channels // ratio,  # 直接整数除法更高效
            kernel_size=1,
            stride=1,
            conv_cfg=conv_cfg,
            act_cfg=act_cfg[0])
        self.conv2 = ConvModule(
            in_channels=channels // ratio,
            out_channels=channels,
            kernel_size=1,
            stride=1,
            conv_cfg=conv_cfg,
            act_cfg=act_cfg[1])

        # 2. 优化的轻量级通道增强
        # 使用单个共享的轻量级卷积代替多个区域卷积
        # 增加较大的reduction ratio以进一步减少参数
        enhanced_ratio = max(ratio * 2, 32)  # 比基础SE模块更大的压缩比
        self.enhanced_reduce = nn.Conv2d(channels, max(4, channels // enhanced_ratio), kernel_size=1, bias=False)
        self.enhanced_expand = nn.Conv2d(max(4, channels // enhanced_ratio), channels, kernel_size=1, bias=False)
        self.act = nn.SiLU(inplace=True)

        # 3. 可学习的通道重要性权重
        self.channel_boost = nn.Parameter(torch.ones(1), requires_grad=True)  # 单个标量参数

    def forward(self, x: Tensor) -> Tensor:
        """Forward function for SELayer."""
        # 原始SE注意力计算
        B, C, H, W = x.shape
        se_weights = self.global_avgpool(x)
        se_weights = self.conv1(se_weights)
        se_weights = self.conv2(se_weights)

        # 应用SE注意力
        se_feat = x * se_weights

        # 轻量级通道增强 - 替代原来复杂的区域处理
        # 1. 选择重要通道（仅计算一次，不使用循环）
        channel_threshold = 0.4
        top_k = max(1, int(C * channel_threshold))

        # 2. 获取每个样本的重要通道掩码
        # 使用更高效的阈值过滤而非topk+循环
        weight_values = se_weights.squeeze(-1).squeeze(-1)
        threshold_value, _ = torch.kthvalue(weight_values, C - top_k + 1, dim=1, keepdim=True)
        threshold_value = threshold_value.unsqueeze(-1).unsqueeze(-1)  # [B, 1, 1, 1]

        # 3. 创建重要通道掩码
        importance_mask = (se_weights >= threshold_value).float()

        # 4. 使用掩码选择并增强重要通道
        # 应用轻量级卷积处理整个特征图，但只增强重要通道区域
        enhanced_feat = self.enhanced_reduce(x)
        enhanced_feat = self.act(enhanced_feat)
        enhanced_feat = self.enhanced_expand(enhanced_feat)

        # 5. 只在重要通道上应用增强，减少计算冗余
        # 使用掩码加权结合原始特征和增强特征
        final_output = se_feat + self.channel_boost * (enhanced_feat * importance_mask)

        return final_output


class CBAM(BaseModule):
    """Convolutional Block Attention Module (CBAM).
    
    实现了CBAM注意力机制，包含通道注意力和空间注意力两个顺序执行的模块。
    参考论文: `CBAM: Convolutional Block Attention Module <https://arxiv.org/abs/1807.06521>`_
    
    Args:
        channels (int): 输入（和输出）的通道数。
        ratio (int): 通道注意力模块中的压缩比，中间通道数为 ``int(channels/ratio)``。
            默认值为16。
        kernel_size (int): 空间注意力模块中卷积核的大小。
            默认值为7。
        conv_cfg (None or dict): 卷积层的配置字典。
            默认值为None，表示使用conv2d。
        act_cfg (dict or Sequence[dict]): 激活层的配置字典。
            如果act_cfg是字典，将配置两个激活层；如果是字典序列，第一个字典配置第一个激活层，
            第二个字典配置第二个激活层。
            默认值为 (dict(type='ReLU'), dict(type='Sigmoid'))
        init_cfg (dict or list[dict], optional): 初始化配置字典。
            默认值为None
    """
    
    def __init__(self,
                 channels: int,
                 ratio: int = 16,
                 kernel_size: int = 7,
                 conv_cfg: OptConfigType = None,
                 act_cfg: MultiConfig = (dict(type='ReLU'),
                                         dict(type='Sigmoid')),
                 init_cfg: OptMultiConfig = None) -> None:
        super().__init__(init_cfg=init_cfg)
        if isinstance(act_cfg, dict):
            act_cfg = (act_cfg, act_cfg)
        assert len(act_cfg) == 2
        assert is_tuple_of(act_cfg, dict)
        
        # 初始化通道注意力模块
        self.channel_attention = ChannelAttention1(
            channels=channels,
            ratio=ratio,
            conv_cfg=conv_cfg,
            act_cfg=act_cfg)
        
        # 初始化空间注意力模块
        self.spatial_attention = SpatialAttention(
            kernel_size=kernel_size,
            conv_cfg=conv_cfg,
            act_cfg=act_cfg[1])  # 空间注意力只使用sigmoid激活
    
    def forward(self, x: Tensor) -> Tensor:
        """CBAM模块的前向传播函数。"""
        # 首先应用通道注意力
        x = self.channel_attention(x)
        # 然后应用空间注意力
        x = self.spatial_attention(x)
        return x


class ChannelAttention1(BaseModule):
    """通道注意力模块。
    
    该模块通过全局平均池化和全局最大池化获取通道维度的特征描述符，
    然后通过共享的MLP进行处理，最后使用sigmoid激活生成通道注意力权重。
    
    Args:
        channels (int): 输入（和输出）的通道数。
        ratio (int): 压缩比，中间通道数为 ``int(channels/ratio)``。
            默认值为16。
        conv_cfg (None or dict): 卷积层的配置字典。
            默认值为None，表示使用conv2d。
        act_cfg (dict or Sequence[dict]): 激活层的配置字典。
            默认值为 (dict(type='ReLU'), dict(type='Sigmoid'))
        init_cfg (dict or list[dict], optional): 初始化配置字典。
            默认值为None
    """
    
    def __init__(self,
                 channels: int,
                 ratio: int = 16,
                 conv_cfg: OptConfigType = None,
                 act_cfg: MultiConfig = (dict(type='ReLU'),
                                         dict(type='Sigmoid')),
                 init_cfg: OptMultiConfig = None) -> None:
        super().__init__(init_cfg=init_cfg)
        if isinstance(act_cfg, dict):
            act_cfg = (act_cfg, act_cfg)
        assert len(act_cfg) == 2
        assert is_tuple_of(act_cfg, dict)
        
        # 全局平均池化
        self.global_avgpool = nn.AdaptiveAvgPool2d(1)
        # 全局最大池化
        self.global_maxpool = nn.AdaptiveMaxPool2d(1)
        
        # 共享的MLP，包含两个全连接层（用1x1卷积实现）
        self.conv1 = ConvModule(
            in_channels=channels,
            out_channels=channels // ratio,
            kernel_size=1,
            stride=1,
            conv_cfg=conv_cfg,
            act_cfg=act_cfg[0])
        
        self.conv2 = ConvModule(
            in_channels=channels // ratio,
            out_channels=channels,
            kernel_size=1,
            stride=1,
            conv_cfg=conv_cfg,
            act_cfg=None)  # 不使用激活，后面单独使用sigmoid
        
        # 最后的sigmoid激活
        self.sigmoid = nn.Sigmoid()
    
    def forward(self, x: Tensor) -> Tensor:
        """通道注意力模块的前向传播函数。"""
        # 计算平均池化特征
        avg_out = self.global_avgpool(x)
        avg_out = self.conv1(avg_out)
        avg_out = self.conv2(avg_out)
        
        # 计算最大池化特征
        max_out = self.global_maxpool(x)
        max_out = self.conv1(max_out)
        max_out = self.conv2(max_out)
        
        # 特征融合
        out = avg_out + max_out
        # 生成注意力权重
        out = self.sigmoid(out)
        # 应用注意力权重
        return x * out


class SpatialAttention(BaseModule):
    """空间注意力模块。
    
    该模块通过通道维度的最大池化和平均池化获取空间特征描述符，
    然后将它们在通道维度上拼接，通过卷积层和sigmoid激活生成空间注意力权重。
    
    Args:
        kernel_size (int): 卷积核大小。
            默认值为7。
        conv_cfg (None or dict): 卷积层的配置字典。
            默认值为None，表示使用conv2d。
        act_cfg (dict): Sigmoid激活层的配置字典。
            默认值为 dict(type='Sigmoid')
        init_cfg (dict or list[dict], optional): 初始化配置字典。
            默认值为None
    """
    
    def __init__(self,
                 kernel_size: int = 7,
                 conv_cfg: OptConfigType = None,
                 act_cfg: dict = dict(type='Sigmoid'),
                 init_cfg: OptMultiConfig = None) -> None:
        super().__init__(init_cfg=init_cfg)
        assert kernel_size % 2 == 1, "kernel_size must be odd"
        
        # 卷积层用于融合空间特征
        self.conv = ConvModule(
            in_channels=2,  # 平均池化和最大池化的结果拼接
            out_channels=1,
            kernel_size=kernel_size,
            stride=1,
            padding=kernel_size // 2,  # 保持空间维度不变
            conv_cfg=conv_cfg,
            act_cfg=act_cfg)
    
    def forward(self, x: Tensor) -> Tensor:
        """空间注意力模块的前向传播函数。"""
        # 在通道维度上计算最大值和平均值
        avg_out = torch.mean(x, dim=1, keepdim=True)
        max_out, _ = torch.max(x, dim=1, keepdim=True)
        
        # 在通道维度上拼接
        out = torch.cat([avg_out, max_out], dim=1)
        
        # 生成空间注意力权重
        out = self.conv(out)
        
        # 应用注意力权重
        return x * out



class CALayer(BaseModule):
    """Coordinate Attention (CA) Module.

    CA is a novel attention mechanism that embeds position information into channel attention.
    It effectively captures both channel-wise relationships and long-range dependencies in spatial dimensions.

    Args:
        channels (int): The input (and output) channels of the CA layer.
        ratio (int): Reduction ratio for the intermediate channels in the MLP.
            Defaults to 16.
        conv_cfg (None or dict): Config dict for convolution layer.
            Defaults to None, which means using conv2d.
        act_cfg (dict or Sequence[dict]): Config dict for activation layer.
            If act_cfg is a dict, two activation layers will be configurated
            by this dict. If act_cfg is a sequence of dicts, the first
            activation layer will be configurated by the first dict and the
            second activation layer will be configurated by the second dict.
            Defaults to (dict(type='ReLU'), dict(type='Sigmoid'))
        init_cfg (dict or list[dict], optional): Initialization config dict.
            Defaults to None
    """

    def __init__(self, 
                 channels: int,
                 ratio: int = 16,
                 conv_cfg: OptConfigType = None,
                 act_cfg: MultiConfig = (dict(type='ReLU'),
                                         dict(type='Sigmoid')),
                 init_cfg: OptMultiConfig = None) -> None:
        super().__init__(init_cfg=init_cfg)
        if isinstance(act_cfg, dict):
            act_cfg = (act_cfg, act_cfg)
        assert len(act_cfg) == 2
        assert is_tuple_of(act_cfg, dict)
        
        # 1. 水平和垂直方向的平均池化，用于编码位置信息
        self.h_pool = nn.AdaptiveAvgPool2d((None, 1))  # 水平方向池化
        self.w_pool = nn.AdaptiveAvgPool2d((1, None))  # 垂直方向池化
        
        # 2. 共享MLP用于信息融合和压缩
        self.mlp = nn.Sequential(
            ConvModule(
                in_channels=channels,  # 输入是两个池化结果的拼接
                out_channels=channels // ratio,
                kernel_size=1,
                stride=1,
                conv_cfg=conv_cfg,
                act_cfg=act_cfg[0]),
            nn.Conv2d(channels // ratio, channels, kernel_size=1, stride=1)
        )
        
        # 3. 最后的激活函数
        self.act = nn.Sigmoid()

    def forward(self, x: Tensor) -> Tensor:
        """Forward function for CALayer."""
        B, C, H, W = x.shape
        
        # 水平和垂直方向的池化，提取位置信息
        h_context = self.h_pool(x)  # [B, C, H, 1]
        w_context = self.w_pool(x)  # [B, C, 1, W]
        
        # 将垂直池化结果转置，使其与水平池化结果在空间维度上对齐
        w_context = w_context.permute(0, 1, 3, 2)  # [B, C, W, 1]
        
        # 沿空间维度拼接水平和垂直特征，融合位置信息
        combined = torch.cat([h_context, w_context], dim=2)  # [B, C, H+W, 1]
        
        # 通过MLP处理融合的特征
        combined = self.mlp(combined)  # [B, C, H+W, 1]
        
        # 分离水平和垂直注意力权重
        h_att, w_att = torch.split(combined, [H, W], dim=2)  # h_att: [B, C, H, 1], w_att: [B, C, W, 1]
        
        # 恢复垂直注意力的维度
        w_att = w_att.permute(0, 1, 3, 2)  # [B, C, 1, W]
        
        # 应用Sigmoid激活函数
        h_att = self.act(h_att)  # [B, C, H, 1]
        w_att = self.act(w_att)  # [B, C, 1, W]
        
        # 先应用水平注意力，再应用垂直注意力
        # 水平注意力：在每个垂直位置上对整个水平方向进行加权
        out = x * h_att  # [B, C, H, W]
        # 垂直注意力：在每个水平位置上对整个垂直方向进行加权
        out = out * w_att  # [B, C, H, W]
        
        return out


class CA_Block(BaseModule):
    """Coordinate Attention Block with ConvModule.
    
    A wrapper that integrates CALayer with convolution layers for easier integration.
    
    Args:
        in_channels (int): Number of input channels.
        out_channels (int): Number of output channels.
        kernel_size (int): Kernel size of the convolution layer.
        stride (int): Stride of the convolution layer.
        padding (int or tuple): Padding of the convolution layer.
        ratio (int): Reduction ratio for the CALayer.
        conv_cfg (None or dict): Config dict for convolution layer.
        act_cfg (dict or Sequence[dict]): Config dict for activation layer.
        init_cfg (dict or list[dict], optional): Initialization config dict.
    """
    
    def __init__(self, 
                 in_channels: int,
                 out_channels: int,
                 kernel_size: int = 1,
                 stride: int = 1,
                 padding: int = 0,
                 ratio: int = 16,
                 conv_cfg: OptConfigType = None,
                 act_cfg: MultiConfig = dict(type='ReLU'),
                 init_cfg: OptMultiConfig = None) -> None:
        super().__init__(init_cfg=init_cfg)
        
        self.conv = ConvModule(
            in_channels=in_channels,
            out_channels=out_channels,
            kernel_size=kernel_size,
            stride=stride,
            padding=padding,
            conv_cfg=conv_cfg,
            act_cfg=act_cfg
        )
        
        self.ca = CALayer(
            channels=out_channels,
            ratio=ratio,
            conv_cfg=conv_cfg
        )
    
    def forward(self, x: Tensor) -> Tensor:
        """Forward function for CA_Block."""
        x = self.conv(x)
        x = self.ca(x)
        return x



class ECALayer(BaseModule):
    """Efficient Channel Attention (ECA) Module.
    
    ECA是一种高效的通道注意力机制，通过局部跨通道交互捕获通道间的依赖关系，
    避免了SE模块中降维带来的副作用，同时显著减少了参数和计算量。
    
    参考论文: `ECA-Net: Efficient Channel Attention for Deep Convolutional Neural Networks <https://arxiv.org/abs/1910.03151>`_
    
    Args:
        channels (int): 输入（和输出）的通道数。
        kernel_size (int): 一维卷积的核大小，用于局部跨通道交互。
            如果为None，则根据通道数自适应计算。默认值为None。
        gamma (float): 用于自适应计算kernel_size的参数。默认值为2.0。
        beta (float): 用于自适应计算kernel_size的参数。默认值为1.0。
        conv_cfg (None or dict): 卷积层的配置字典。
            默认值为None，表示使用conv1d。
        act_cfg (dict): 激活层的配置字典。
            默认值为 dict(type='Sigmoid')
        init_cfg (dict or list[dict], optional): 初始化配置字典。
            默认值为None
    """
    
    def __init__(self,
                 channels: int,
                 kernel_size: int = None,
                 gamma: float = 2.0,
                 beta: float = 1.0,
                 conv_cfg: OptConfigType = None,
                 act_cfg: MultiConfig = dict(type='Sigmoid'),
                 init_cfg: OptMultiConfig = None) -> None:
        super().__init__(init_cfg=init_cfg)
        
        if isinstance(act_cfg, dict):
            act_cfg = (act_cfg, act_cfg)
        assert len(act_cfg) == 1 or len(act_cfg) == 2
        assert is_tuple_of(act_cfg, dict)
        
        self.channels = channels
        
        # 自适应计算kernel_size
        if kernel_size is None:
            kernel_size = self._get_adaptive_kernel_size(channels, gamma, beta)
        
        # 确保kernel_size为奇数
        if kernel_size % 2 == 0:
            kernel_size += 1
        
        self.kernel_size = kernel_size
        
        # 全局平均池化
        self.global_avgpool = nn.AdaptiveAvgPool2d(1)
        
        # 一维卷积用于局部跨通道交互
        # 使用groups=1，kernel_size决定局部交互的范围
        self.conv = nn.Conv1d(
            in_channels=1,
            out_channels=1,
            kernel_size=kernel_size,
            padding=kernel_size // 2,
            bias=False
        )
        
        # 激活函数
        if len(act_cfg) == 1:
            self.act = nn.Sigmoid()
        else:
            self.act = nn.Sequential(
                ConvModule(
                    in_channels=1,
                    out_channels=1,
                    kernel_size=1,
                    conv_cfg=conv_cfg,
                    act_cfg=act_cfg[0]
                ),
                ConvModule(
                    in_channels=1,
                    out_channels=1,
                    kernel_size=1,
                    conv_cfg=conv_cfg,
                    act_cfg=act_cfg[1]
                )
            )
    
    def _get_adaptive_kernel_size(self, channels: int, gamma: float, beta: float) -> int:
        """根据通道数自适应计算kernel_size。
        
        使用公式: kernel_size = |log2(C) + beta| * gamma，其中C为通道数。
        结果为奇数，且最小为3。
        
        Args:
            channels (int): 通道数。
            gamma (float): 缩放参数。
            beta (float): 偏移参数。
            
        Returns:
            int: 自适应的kernel_size。
        """
        kernel_size = int(abs(math.log2(channels) + beta) * gamma)
        kernel_size = max(kernel_size, 3)  # 确保最小为3
        if kernel_size % 2 == 0:
            kernel_size += 1  # 确保为奇数
        return kernel_size
    
    def forward(self, x: Tensor) -> Tensor:
        """ECA模块的前向传播函数。
        
        Args:
            x (Tensor): 输入特征图，形状为 [B, C, H, W]。
            
        Returns:
            Tensor: 经过通道注意力加权的特征图，形状为 [B, C, H, W]。
        """
        # 保存原始输入
        identity = x
        
        # 全局平均池化，获取每个通道的全局信息
        # 形状: [B, C, H, W] -> [B, C, 1, 1]
        y = self.global_avgpool(x)
        
        # 调整形状以适配一维卷积
        # [B, C, 1, 1] -> [B, C]
        y = y.squeeze(-1).squeeze(-1)
        
        # 添加维度以适配一维卷积的输入格式
        # [B, C] -> [B, 1, C]
        y = y.unsqueeze(1)
        
        # 一维卷积进行局部跨通道交互
        # kernel_size决定每个通道与多少个相邻通道进行交互
        y = self.conv(y)  # [B, 1, C]
        
        # 恢复原始维度
        # [B, 1, C] -> [B, C, 1, 1]
        y = y.unsqueeze(-1).unsqueeze(-1)
        
        # 应用激活函数生成注意力权重
        y = self.act(y)
        
        # 将注意力权重应用到原始特征图上
        # 广播机制: [B, C, 1, 1] * [B, C, H, W] -> [B, C, H, W]
        return identity * y.expand_as(identity)


class ECA_Block(BaseModule):
    """Efficient Channel Attention Block with ConvModule。
    
    将ECA注意力与卷积层结合的封装块，便于在网络中集成。
    
    Args:
        in_channels (int): 输入通道数。
        out_channels (int): 输出通道数。
        kernel_size (int): 卷积层的核大小。
        stride (int): 卷积层的步长。
        padding (int or tuple): 卷积层的填充。
        eca_kernel_size (int): ECA模块的一维卷积核大小。
        gamma (float): 自适应计算kernel_size的参数。
        beta (float): 自适应计算kernel_size的参数。
        conv_cfg (None or dict): 卷积层的配置字典。
        act_cfg (dict or Sequence[dict]): 激活层的配置字典。
        init_cfg (dict or list[dict], optional): 初始化配置字典。
    """
    
    def __init__(self,
                 in_channels: int,
                 out_channels: int,
                 kernel_size: int = 1,
                 stride: int = 1,
                 padding: int = 0,
                 eca_kernel_size: int = None,
                 gamma: float = 2.0,
                 beta: float = 1.0,
                 conv_cfg: OptConfigType = None,
                 act_cfg: MultiConfig = dict(type='ReLU'),
                 init_cfg: OptMultiConfig = None) -> None:
        super().__init__(init_cfg=init_cfg)
        
        self.conv = ConvModule(
            in_channels=in_channels,
            out_channels=out_channels,
            kernel_size=kernel_size,
            stride=stride,
            padding=padding,
            conv_cfg=conv_cfg,
            act_cfg=act_cfg
        )
        
        self.eca = ECALayer(
            channels=out_channels,
            kernel_size=eca_kernel_size,
            gamma=gamma,
            beta=beta,
            conv_cfg=conv_cfg
        )
    
    def forward(self, x: Tensor) -> Tensor:
        """ECA_Block的前向传播函数。"""
        x = self.conv(x)
        x = self.eca(x)
        return x



class DyReLU(BaseModule):
    """Dynamic ReLU (DyReLU) module.

    See `Dynamic ReLU <https://arxiv.org/abs/2003.10027>`_ for details.
    Current implementation is specialized for task-aware attention in DyHead.
    HSigmoid arguments in default act_cfg follow DyHead official code.
    https://github.com/microsoft/DynamicHead/blob/master/dyhead/dyrelu.py

    Args:
        channels (int): The input (and output) channels of DyReLU module.
        ratio (int): Squeeze ratio in Squeeze-and-Excitation-like module,
            the intermediate channel will be ``int(channels/ratio)``.
            Defaults to 4.
        conv_cfg (None or dict): Config dict for convolution layer.
            Defaults to None, which means using conv2d.
        act_cfg (dict or Sequence[dict]): Config dict for activation layer.
            If act_cfg is a dict, two activation layers will be configurated
            by this dict. If act_cfg is a sequence of dicts, the first
            activation layer will be configurated by the first dict and the
            second activation layer will be configurated by the second dict.
            Defaults to (dict(type='ReLU'), dict(type='HSigmoid', bias=3.0,
            divisor=6.0))
        init_cfg (dict or list[dict], optional): Initialization config dict.
            Defaults to None
    """

    def __init__(self,
                 channels: int,
                 ratio: int = 4,
                 conv_cfg: OptConfigType = None,
                 act_cfg: MultiConfig = (dict(type='ReLU'),
                                         dict(
                                             type='HSigmoid',
                                             bias=3.0,
                                             divisor=6.0)),
                 init_cfg: OptMultiConfig = None) -> None:
        super().__init__(init_cfg=init_cfg)
        if isinstance(act_cfg, dict):
            act_cfg = (act_cfg, act_cfg)
        assert len(act_cfg) == 2
        assert is_tuple_of(act_cfg, dict)
        self.channels = channels
        self.expansion = 4  # for a1, b1, a2, b2
        self.global_avgpool = nn.AdaptiveAvgPool2d(1)
        self.conv1 = ConvModule(
            in_channels=channels,
            out_channels=int(channels / ratio),
            kernel_size=1,
            stride=1,
            conv_cfg=conv_cfg,
            act_cfg=act_cfg[0])
        self.conv2 = ConvModule(
            in_channels=int(channels / ratio),
            out_channels=channels * self.expansion,
            kernel_size=1,
            stride=1,
            conv_cfg=conv_cfg,
            act_cfg=act_cfg[1])

    def forward(self, x: Tensor) -> Tensor:
        """Forward function."""
        coeffs = self.global_avgpool(x)
        coeffs = self.conv1(coeffs)
        coeffs = self.conv2(coeffs) - 0.5  # value range: [-0.5, 0.5]
        a1, b1, a2, b2 = torch.split(coeffs, self.channels, dim=1)
        a1 = a1 * 2.0 + 1.0  # [-1.0, 1.0] + 1.0
        a2 = a2 * 2.0  # [-1.0, 1.0]
        out = torch.max(x * a1 + b1, x * a2 + b2)
        return out


class ChannelAttention(BaseModule):
    """Channel attention Module.

    Args:
        channels (int): The input (and output) channels of the attention layer.
        init_cfg (dict or list[dict], optional): Initialization config dict.
            Defaults to None
    """

    def __init__(self, channels: int, init_cfg: OptMultiConfig = None) -> None:
        super().__init__(init_cfg=init_cfg)
        self.global_avgpool = nn.AdaptiveAvgPool2d(1)
        self.fc = nn.Conv2d(channels, channels, 1, 1, 0, bias=True)
        if digit_version(torch.__version__) < (1, 7, 0):
            self.act = nn.Hardsigmoid()
        else:
            self.act = nn.Hardsigmoid(inplace=True)

    def forward(self, x: Tensor) -> Tensor:
        """Forward function for ChannelAttention."""
        with torch.cuda.amp.autocast(enabled=False):
            out = self.global_avgpool(x)
        out = self.fc(out)
        out = self.act(out)
        return x * out
