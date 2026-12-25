import torch
import torch.nn as nn
import torch.nn.functional as F

IMG_W = 144
IMG_H = 400
MIN_AREA = 10


class DoubleConv(nn.Module):
    """(Conv -> BatchNorm -> ReLU) x 2"""

    def __init__(self, cin: int, cout: int):
        super().__init__()
        self.double_conv = nn.Sequential(
            nn.Conv2d(cin, cout, 3, padding=1, bias=False),
            nn.BatchNorm2d(cout),
            nn.ReLU(inplace=True),
            nn.Conv2d(cout, cout, 3, padding=1, bias=False),
            nn.BatchNorm2d(cout),
            nn.ReLU(inplace=True),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.double_conv(x)


class UNetPyTorch(nn.Module):
    """U-Net architecture matching the KolektorSDD2 notebook (base=32, ~7.8M params)."""

    def __init__(self, n_channels: int = 3, n_classes: int = 1, base: int = 32):
        super().__init__()
        c = [base, base * 2, base * 4, base * 8, base * 16]
        self.inc = DoubleConv(n_channels, c[0])
        self.down1 = nn.Sequential(nn.MaxPool2d(2), DoubleConv(c[0], c[1]))
        self.down2 = nn.Sequential(nn.MaxPool2d(2), DoubleConv(c[1], c[2]))
        self.down3 = nn.Sequential(nn.MaxPool2d(2), DoubleConv(c[2], c[3]))
        self.down4 = nn.Sequential(nn.MaxPool2d(2), DoubleConv(c[3], c[4]))
        self.up1 = nn.ConvTranspose2d(c[4], c[3], 2, stride=2)
        self.conv1 = DoubleConv(c[3] * 2, c[3])
        self.up2 = nn.ConvTranspose2d(c[3], c[2], 2, stride=2)
        self.conv2 = DoubleConv(c[2] * 2, c[2])
        self.up3 = nn.ConvTranspose2d(c[2], c[1], 2, stride=2)
        self.conv3 = DoubleConv(c[1] * 2, c[1])
        self.up4 = nn.ConvTranspose2d(c[1], c[0], 2, stride=2)
        self.conv4 = DoubleConv(c[0] * 2, c[0])
        self.outc = nn.Conv2d(c[0], n_classes, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x1 = self.inc(x)
        x2 = self.down1(x1)
        x3 = self.down2(x2)
        x4 = self.down3(x3)
        x5 = self.down4(x4)
        x = self.conv1(torch.cat([self.up1(x5), x4], dim=1))
        x = self.conv2(torch.cat([self.up2(x), x3], dim=1))
        x = self.conv3(torch.cat([self.up3(x), x2], dim=1))
        x = self.conv4(torch.cat([self.up4(x), x1], dim=1))
        return self.outc(x)


def dice_loss(logits: torch.Tensor, targets: torch.Tensor, eps: float = 1.0) -> torch.Tensor:
    probs = torch.sigmoid(logits)
    return 1.0 - (2.0 * (probs * targets).sum() + eps) / (
        probs.sum() + targets.sum() + eps
    )


def bce_dice_loss(logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
    return F.binary_cross_entropy_with_logits(logits, targets) + dice_loss(logits, targets)


@torch.no_grad()
def update_ema_variables(
    student: nn.Module,
    teacher: nn.Module,
    alpha: float,
    global_step: int,
) -> None:
    """Update teacher parameters as EMA of student parameters and copy BatchNorm buffers."""
    eff_alpha = min(1.0 - 1.0 / (global_step + 1), alpha)
    for t_p, s_p in zip(teacher.parameters(), student.parameters()):
        t_p.data.mul_(eff_alpha).add_(s_p.data, alpha=1.0 - eff_alpha)
    for t_b, s_b in zip(teacher.buffers(), student.buffers()):
        t_b.copy_(s_b)


def consistency_weight(
    epoch: int,
    max_weight: float = 1.0,
    rampup_epochs: int = 5,
) -> float:
    return max_weight * min(1.0, epoch / max(rampup_epochs, 1))
