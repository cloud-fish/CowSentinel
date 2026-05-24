"""
Creates a MobileNeXt Model as defined in:
Zhou Daquan, Qibin Hou, Yunpeng Chen, Jiashi Feng, Shuicheng Yan
Rethinking Bottleneck Structure for Efficient Mobile Network Design
arXiv preprint arXiv:2007.02269.
import from https://github.com/d-li14/mobilenetv2.pytorch
"""

import torch.nn as nn
import math
import torch
__all__ = ['mobilenext']
from .coordattention import CoordAtt
from .DynamicConv import Dynamic_conv3d
from .non_localBlock import _NonLocalBlockND
from .GlobalContextBlock import ContextBlock
from .mixconv import MixConv2d
def _make_divisible(v, divisor, min_value=None):
    """
    This function is taken from the original tf repo.
    It ensures that all layers have a channel number that is divisible by 8
    It can be seen here:
    https://github.com/tensorflow/models/blob/master/research/slim/nets/mobilenet/mobilenet.py
    :param v:
    :param divisor:
    :param min_value:
    :return:
    """
    if min_value is None:
        min_value = divisor
    new_v = max(min_value, int(v + divisor / 2) // divisor * divisor)
    # Make sure that round down does not go down by more than 10%.
    if new_v < 0.9 * v:
        new_v += divisor
    return new_v

class eca_layer(nn.Module):
    """Constructs a ECA module.
    Args:
        channel: Number of channels of the input feature map
        k_size: Adaptive selection of kernel size
    """
    def __init__(self, k_size=3):
        super(eca_layer, self).__init__()
        self.avg_pool = nn.AdaptiveAvgPool3d(1)
        self.conv = nn.Conv1d(1, 1, kernel_size=k_size, padding=(k_size - 1) // 2, bias=False)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x):

        # feature descriptor on the global spatial information
        y = self.avg_pool(x)
        # Two different branches of ECA module
        y = self.conv(y.squeeze(-1).squeeze(-1).transpose(-1, -2))
        y = y.transpose(-1, -2).unsqueeze(-1).unsqueeze(-1)

        # Multi-scale information fusion
        y = self.sigmoid(y)

        return x * y.expand_as(x)

def conv_3x3_bn(inp, oup, stride):

    return nn.Sequential(
        nn.Conv3d(inp, oup, (3, 3, 3), stride, (1, 1, 1), bias=False),
        # nn.Conv3d(oup, oup, (3, 1, 1), stride, (1, 0, 0), bias=False),
        nn.BatchNorm3d(oup),
        nn.ReLU6(inplace=True)
    )


class SandGlass(nn.Module):
    def __init__(self, inp, oup, stride, reduction_ratio):
        super(SandGlass, self).__init__()
        assert stride in [1, 2]
        # round()杩斿洖鍥涜垗浜斿叆鍊?
        hidden_dim = round(inp // reduction_ratio)
        self.identity = stride == 1 and inp == oup

        self.conv = nn.Sequential(
            # dw
            nn.Conv3d(inp, inp,3, 1, 1, groups=inp, bias=False),
            nn.BatchNorm3d(inp),
            nn.ReLU6(inplace=True),
            # pw-linear
            nn.Conv3d(inp, hidden_dim, 1, 1, 0, bias=False),
            nn.BatchNorm3d(hidden_dim),
            # pw
            nn.Conv3d(hidden_dim, oup, 1, 1, 0, bias=False),
            nn.BatchNorm3d(oup),
            nn.ReLU6(inplace=True),
            # nn.Hardswish(),
            # dw-linear
            nn.Conv3d(oup, oup, 3, stride, 1, groups=oup, bias=False),
            nn.BatchNorm3d(oup),
            eca_layer(),
        )
    def forward(self, x):
        if self.identity:
            return x + self.conv(x)
        else:
            return self.conv(x)

class SandGlass_attention(nn.Module):
    def __init__(self, inp, oup, stride, reduction_ratio):
        super(SandGlass_attention, self).__init__()
        assert stride in [1, 2]

        hidden_dim = round(inp // reduction_ratio)
        self.identity = stride == 1 and inp == oup

        self.conv = nn.Sequential(
            # dw
            nn.Conv3d(inp, inp, 3, 1, 1, groups=inp, bias=False),
            nn.BatchNorm3d(inp),
            nn.ReLU6(inplace=True),
            # pw-linear
            nn.Conv3d(inp, hidden_dim, 1, 1, 0, bias=False),
            nn.BatchNorm3d(hidden_dim),
            # pw
            nn.Conv3d(hidden_dim, oup, 1, 1, 0, bias=False),
            nn.BatchNorm3d(oup),
            nn.ReLU6(inplace=True),
            # dw-linear
            nn.Conv3d(oup, oup, 3, stride, 1, groups=oup, bias=False),
            nn.BatchNorm3d(oup),
            # attention
            ContextBlock(inplanes=oup, ratio=1. / 16., pooling_type='att'),
        )
    def forward(self, x):
        if self.identity:
            return x + self.conv(x)
        else:
            return self.conv(x)

class MobileNeXt(nn.Module):
    def __init__(self, num_classes=1000, width_mult=1.):
        super(MobileNeXt, self).__init__()
        # setting of sandglass blocks
        self.cfgs = [
            # t, c, n, s
            [2,   96, 1, 2],
            [6,  144, 1, 1],
            [6,  192, 3, 2],
            [6,  288, 3, 2],
            [6,  384, 4, 1],
            [6,  576, 4, 2],
            [6,  960, 3, 1],
            [6, 1280, 1, 1],
        ]

        # building first layer
        input_channel = _make_divisible(32 * width_mult, 8)
        layers = [conv_3x3_bn(3, input_channel, 2)]
        # building inverted residual blocks
        block = SandGlass
        block_attention = SandGlass_attention
        for t, c, n, s in self.cfgs:
            output_channel = _make_divisible(c * width_mult, 8)
            # if c==1280:
            #     for i in range(n):
            #         layers.append(block_attention(input_channel, output_channel, s if i == 0 else 1, t))
            #         input_channel = output_channel
            # else:
            #     for i in range(n):
            #         layers.append(block(input_channel, output_channel, s if i == 0 else 1, t))
            #         input_channel = output_channel
            for i in range(n):
                layers.append(block(input_channel, output_channel, s if i == 0 else 1, t))
                input_channel = output_channel
        self.features = nn.Sequential(*layers)
        self.avgpool = nn.AdaptiveAvgPool3d((1, 1, 1))

        self.classifier = nn.Linear(output_channel, num_classes)

        self._initialize_weights()

    def forward(self, x):
        x = self.features(x)
        x = self.avgpool(x)
        x = x.view(x.size(0), -1)
        x = self.classifier(x)
        return x

    def _initialize_weights(self):
        for m in self.modules():
            if isinstance(m, nn.Conv2d):
                n = m.kernel_size[0] * m.kernel_size[1] * m.out_channels
                m.weight.data.normal_(0, math.sqrt(2. / n))
                if m.bias is not None:
                    m.bias.data.zero_()
            elif isinstance(m, nn.BatchNorm2d):
                m.weight.data.fill_(1)
                m.bias.data.zero_()
            elif isinstance(m, nn.Linear):
                m.weight.data.normal_(0, 0.01)
                m.bias.data.zero_()

def mobilenext(**kwargs):
    """
    Constructs a MobileNeXt model
    """
    return MobileNeXt(**kwargs)
if __name__ == '__main__':
    input_var = torch.randn(4, 3, 16, 224, 224).cuda()
    model = eca_layer(3).cuda()
    output = model(input_var)
    # import IPython
    # IPython.embed()
    model = mobilenext(num_classes=5, width_mult=1.).cuda()
    print(model)
    output = model(input_var)
    print(output.shape)
