
__all__ = [
    'mobilenet_v2','shufflenet_v2_x0_5','shufflenet_v2_x1_0','shufflenet_v2_x1_0','shufflenet_v2_x1_5','shufflenet_v2_x2_0','squeezenet1_0','squeezenet1_1'
]

import torch.nn as nn
import torchvision


class Mobilenetv2(nn.Module):
    def __init__(self,pretrained=True):
        super(Mobilenetv2, self).__init__()

        self.pretrained = pretrained
        mobilenet = torchvision.models.mobilenet_v2(pretrained= self.pretrained)
        self.features = mobilenet.features
        self.dim = 1280

    def forward(self,x):

        x = self.features(x)

        return x

class Shufflenetv2(nn.Module):
    def __init__(self, name, pretrained=True):
        super(Shufflenetv2, self).__init__()

        self.name = name
        self.pretrained = pretrained

        if self.name == 'shufflenet_v2_x0_5':
            self.dim = 1024
            self.shufflenet = torchvision.models.shufflenet_v2_x0_5(pretrained=self.pretrained)
        if self.name == 'shufflenet_v2_x1_0':
            self.dim = 1024
            self.shufflenet = torchvision.models.shufflenet_v2_x1_0(pretrained=self.pretrained)
        if self.name == 'shufflenet_v2_x1_5':
            self.dim = 1024
            self.shufflenet = torchvision.models.shufflenet_v2_x1_5(pretrained=self.pretrained)
        if self.name == 'shufflenet_v2_x2_0':
            self.dim = 1024
            self.shufflenet = torchvision.models.shufflenet_v2_x2_0(pretrained=self.pretrained)

        self.conv1= self.shufflenet.conv1
        self.maxpool = self.shufflenet.maxpool
        self.stage2 = self.shufflenet.stage2
        self.stage3 = self.shufflenet.stage3
        self.stage4 = self.shufflenet.stage4
        self.conv5 = self.shufflenet.conv5

    def forward(self,x):

        x = self.conv1(x)
        x = self.maxpool(x)
        x = self.stage2(x)
        x = self.stage3(x)
        x = self.stage4(x)
        x = self.conv5(x)

        return x

class Squeezenet(nn.Module):
    def __init__(self, name ,pretrained=True):
        super(Squeezenet, self).__init__()
        self.pretrained = pretrained
        self.name = name

        if self.name == 'squeezenet1_0':
            squeezenet = torchvision.models.squeezenet1_0()
            self.features = squeezenet.features
            self.dim = 512
        if self.name == 'squeezenet1_1':
            squeezenet = torchvision.models.squeezenet1_1()
            self.features = squeezenet.features
            self.dim = 512

    def forward(self,x):

        x = self.features(x)

        return x

def mobilenet_v2(pretrained=True, **kwargs):
    return Mobilenetv2(pretrained=pretrained)

def shufflenet_v2_x0_5(pretrained=True, **kwargs):
    return Shufflenetv2(name='shufflenet_v2_x0_5', pretrained=pretrained)

def shufflenet_v2_x1_0(pretrained=True, **kwargs):
    return Shufflenetv2(name='shufflenet_v2_x1_0', pretrained=pretrained)

def shufflenet_v2_x1_5(pretrained=True, **kwargs):
    return Shufflenetv2(name='shufflenet_v2_x1_5', pretrained=pretrained)

def shufflenet_v2_x2_0(pretrained=True, **kwargs):
    return Shufflenetv2(name='shufflenet_v2_x2_0', pretrained=pretrained)

def squeezenet1_0(pretrained=True, **kwargs):
    return Squeezenet(name = 'squeezenet1_0',pretrained=True)

def squeezenet1_1(pretrained=True, **kwargs):
    return Squeezenet(name = 'squeezenet1_1',pretrained=True)