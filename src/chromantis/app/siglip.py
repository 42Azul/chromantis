"""Local SigLIP inference on the small JPEGs returned by the curation server."""

from __future__ import annotations

import hashlib
from io import BytesIO
from pathlib import Path


MODEL = "Xenova/siglip-base-patch16-224"
REVISION = "4649052661e53c7000355844105f8a1792088239"
VERSION = REVISION + "-int8-es-1"
ASSETS = {
    "model_quantized.onnx": "9171eb00c38b9ec82f924877356d008b79e3285dbac7cd10965827bee30c9a99",
    "tokenizer.json": "4a17c975210be5ab4c36b47d8dae4eefb866dbfb1e676e394aad85dc30a3ae08",
}

# Store the Spanish label only. Avoid identity, age, relationship, place
# names, sensitive traits, and transcribed text. Bump VERSION for any change.
PROMPTS = {
    "playa": "a sandy beach",
    "mar": "the sea and ocean waves",
    "costa": "a rocky coastline",
    "barco": "a boat on the water",
    "piscina": "a swimming pool",
    "río": "a river",
    "lago": "a lake",
    "cascada": "a waterfall",
    "montaña": "a mountain landscape",
    "bosque": "a forest",
    "árboles": "trees",
    "campo": "a countryside landscape",
    "flores": "flowers",
    "jardín": "a garden",
    "parque": "a public park",
    "nieve": "a snowy landscape",
    "atardecer": "a sunset",
    "nubes": "clouds in the sky",
    "noche": "a nighttime scene",
    "paisaje": "a natural landscape",
    "ciudad": "a cityscape",
    "calle": "a street",
    "edificios": "buildings",
    "plaza": "a town square",
    "puente": "a bridge",
    "castillo": "a castle",
    "monumento": "a monument",
    "fuente": "a water fountain",
    "carretera": "a road",
    "coche": "a car",
    "tren": "a train",
    "avión": "an airplane",
    "bicicleta": "a bicycle",
    "perro": "a dog",
    "gato": "a cat",
    "caballo": "a horse",
    "pájaros": "birds",
    "animales": "animals",
    "retrato": "a portrait of one person",
    "foto de grupo": "a group of people posing together for a photo",
    "primer plano": "a close-up of a face",
    "autofoto": "a selfie",
    "paseo": "people walking outdoors",
    "senderismo": "people hiking on a trail",
    "natación": "people swimming",
    "deporte": "people playing sports",
    "fútbol": "people playing soccer",
    "baile": "people dancing",
    "concierto": "a live music concert on a stage",
    "fiesta": "a party with decorations",
    "globos": "party balloons",
    "tarta": "a cake",
    "velas": "lit candles",
    "regalos": "wrapped presents",
    "árbol de Navidad": "a decorated Christmas tree",
    "comida": "a plate of food",
    "mesa": "a table set for a meal",
    "restaurante": "people dining in a restaurant",
    "cocina": "a kitchen",
    "salón": "a living room",
    "juguetes": "toys",
    "dibujo": "a drawing",
    "blanco y negro": "a black and white photograph",
}


def verify_assets(directory: Path) -> None:
    for name, digest in ASSETS.items():
        file = directory / name
        if not file.is_file():
            raise ValueError(f"Falta {name}. Consulta la guía de catalogación visual.")
        with file.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"El archivo {name} no coincide con la versión verificada.")


class SiglipTagger:
    def __init__(self, directory: Path, threads: int = 3):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        verify_assets(directory)
        tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        # This checkpoint pads with EOS, even though its vocabulary includes <pad>.
        tokenizer.enable_padding(length=64, pad_id=tokenizer.token_to_id("</s>"), pad_token="</s>")
        tokenizer.enable_truncation(max_length=64)
        texts = tokenizer.encode_batch([f"this is a photo of {phrase.lower()}." for phrase in PROMPTS.values()])
        self.inputs = np.asarray([text.ids for text in texts], dtype=np.int64)
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        self.model = ort.InferenceSession(
            str(directory / "model_quantized.onnx"), options, providers=["CPUExecutionProvider"],
        )

    @staticmethod
    def _pixels(preview: bytes):
        import numpy as np
        from PIL import Image

        with Image.open(BytesIO(preview), formats=("JPEG",)) as image:
            if max(image.size) > 480:
                raise ValueError("La imagen recibida excede el límite de la vista previa.")
            image = image.convert("RGB").resize((224, 224), Image.Resampling.BICUBIC)
            return (np.asarray(image, dtype=np.float32) / 127.5 - 1).transpose(2, 0, 1)

    def classify(self, previews: list[bytes]) -> list[list[str]]:
        import numpy as np

        pixels = np.stack([self._pixels(preview) for preview in previews])
        scores, = self.model.run(["logits_per_image"], {"pixel_values": pixels, "input_ids": self.inputs})
        if scores.shape != (len(previews), len(PROMPTS)) or not np.isfinite(scores).all():
            raise ValueError("Respuesta inesperada del modelo.")
        return [select_labels(row) for row in scores]


def select_labels(logits) -> list[str]:
    # SigLIP uses independent sigmoid scores. Never force a best match.
    ranked = sorted(zip(PROMPTS, logits, strict=True), key=lambda item: item[1], reverse=True)
    return [label.lower() for label, score in ranked if score >= 0][:6]
