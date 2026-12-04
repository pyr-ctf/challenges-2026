"""The SAS camera's model: torchvision MobileNetV2, ImageNet weights, no resize.

Shared by app.py (runtime) and gen_original.py (build-time sanity check), so both see
exactly the same preprocessing the players are told about (static/preprocess.py).
"""
import numpy as np
import torch
from PIL import Image
from torchvision import models, transforms

torch.set_num_threads(1)

TARGET_CLASS_NAME = "Great Pyrenees"  # ImageNet index 257 (the patou)
IMAGE_SIZE = (224, 224)

_weights = models.MobileNet_V2_Weights.IMAGENET1K_V1
_model = models.mobilenet_v2(weights=_weights).eval()
for _p in _model.parameters():
    _p.requires_grad = False

CATEGORIES = _weights.meta["categories"]
TARGET_IDX = CATEGORIES.index(TARGET_CLASS_NAME)

_preprocess = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


def classify(img: Image.Image) -> np.ndarray:
    """Softmax probabilities (1000,) for an RGB 224x224 image."""
    with torch.no_grad():
        logits = _model(_preprocess(img).unsqueeze(0))
        return torch.softmax(logits, dim=1)[0].numpy()
