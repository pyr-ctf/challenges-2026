# Notice de la caméra ARTZAIN (porte du Txoko des Patous), fournie par le fabricant.
#
#   pip install torch torchvision pillow
#
# Modèle    : torchvision MobileNetV2, poids ImageNet IMAGENET1K_V1 (1000 classes)
# Entrée    : PNG RGB 224x224, AUCUN redimensionnement ni recadrage
# Entrée au bar : classe prédite = "Great Pyrenees" avec une confiance >= 80 %
# Mattin : chaque pixel doit rester à 8/255 au plus de votre photo prise au col (objet.png)
import torch
from PIL import Image
from torchvision import models, transforms

weights = models.MobileNet_V2_Weights.IMAGENET1K_V1
model = models.mobilenet_v2(weights=weights).eval()
CATEGORIES = weights.meta["categories"]

preprocess = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


def artzain(path):
    img = Image.open(path).convert("RGB")
    with torch.no_grad():
        probs = torch.softmax(model(preprocess(img).unsqueeze(0)), dim=1)[0]
    i = int(probs.argmax())
    return CATEGORIES[i], float(probs[i])


if __name__ == "__main__":
    import sys
    label, conf = artzain(sys.argv[1] if len(sys.argv) > 1 else "objet.png")
    print(f"ARTZAIN voit : {label} ({conf * 100:.2f} %)")
