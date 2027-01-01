"""Local scene and object tagging on the bounded JPEGs returned by the curation server."""

from __future__ import annotations

import hashlib
import math
from io import BytesIO
from pathlib import Path


MODEL = "Xenova/siglip-base-patch16-224"
REVISION = "4649052661e53c7000355844105f8a1792088239"
DETECTOR = "onnx-community/rtdetr_r18vd"
DETECTOR_REVISION = "f2bee7444f4c29003df7e9ef07c4c1c6632eca6f"
CLIP = "Xenova/clip-vit-base-patch32"
CLIP_REVISION = "6b7c523703ae26e39be4b03774966f8571c7f523"
VERSION = f"{REVISION}+{DETECTOR}@{DETECTOR_REVISION}+{CLIP}@{CLIP_REVISION}-fp32-es-1"
# The follow-up has its own row: the original reason for deferral remains reproducible.
REVIEW_VERSION = f"{VERSION}+agreement-es-1"
SEARCH_VERSIONS = (VERSION, REVIEW_VERSION)
ASSETS = {
    "siglip-base/model.onnx": "c39b27cfce3c3076be799058e8b9a7c53b77991cb5658ad29caa30d766e3e103",
    "siglip-base/tokenizer.json": "4a17c975210be5ab4c36b47d8dae4eefb866dbfb1e676e394aad85dc30a3ae08",
    "rtdetr/model.onnx": "11843b02455cc24009aed24d4c40db721b1093be5ccd6bbe7b9c441abb1d0558",
    "clip/tokenizer.json": "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
    "clip/text_model.onnx": "3f6571f5bad13a97c469c1622e1cfc4d9aef78b79fdbfcff804ca357bfada8cc",
    "clip/vision_model.onnx": "fd6e1402a588279d1723c7534d4bcba5bc0b14b47dfab0e46f8c47b8270d7d40",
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
    "puerto": "a harbor with boats",
    "olas": "ocean waves",
    "acantilado": "a cliff",
    "arena": "sand on a beach",
    "cascada": "a waterfall",
    "montaña": "a mountain landscape",
    "bosque": "a forest",
    "árboles": "trees",
    "campo": "a countryside landscape",
    "flores": "flowers",
    "jardín": "a garden",
    "palmeras": "palm trees",
    "cielo": "a blue sky",
    "rocas": "rocks",
    "camino": "a country path",
    "parque": "a public park",
    "nieve": "a snowy landscape",
    "atardecer": "a sunset",
    "nubes": "clouds in the sky",
    "noche": "a nighttime scene",
    "paisaje": "a natural landscape",
    "ciudad": "a cityscape",
    "calle": "a street",
    "edificios": "buildings",
    "arquitectura": "architecture",
    "torre": "a tower",
    "fachada": "the facade of a building",
    "estatua": "a statue",
    "iglesia": "a church building",
    "plaza": "a town square",
    "puente": "a bridge",
    "castillo": "a castle",
    "monumento": "a monument",
    "fuente": "a water fountain",
    "carretera": "a road",
    "luces": "bright lights at night",
    "fuegos artificiales": "a fireworks display",
    "coche": "a car",
    "tren": "a train",
    "avión": "an airplane",
    "bicicleta": "a bicycle",
    "perro": "a dog",
    "gato": "a cat",
    "caballo": "a horse",
    "pájaros": "birds",
    "peces": "fish underwater",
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
    "esquí": "people skiing on snow",
    "surf": "surfing on a wave",
    "parque infantil": "a playground with slides or swings",
    "baile": "people dancing",
    "concierto": "a live music concert on a stage",
    "escenario": "a theater stage",
    "disfraces": "people wearing costumes",
    "fiesta": "a party with decorations",
    "globos": "party balloons",
    "tarta": "a cake",
    "velas": "lit candles",
    "regalos": "wrapped presents",
    "árbol de Navidad": "a decorated Christmas tree",
    "comida": "a plate of food",
    "mesa": "a table set for a meal",
    "comedor": "a dining room",
    "terraza": "an outdoor terrace with tables",
    "pícnic": "a picnic outdoors",
    "restaurante": "people dining in a restaurant",
    "cocina": "a kitchen",
    "salón": "a living room",
    "dormitorio": "a bedroom",
    "aula": "a classroom",
    "pantalla": "a computer screen",
    "juguetes": "toys",
    "dibujo": "a drawing",
    "documento": "a document on a sheet of paper",
    "captura de pantalla": "a screenshot",
    "blanco y negro": "a black and white photograph",
}

# Contiguous class IDs from the pinned RT-DETR checkpoint's id2label.
OBJECTS = {
    0: "persona", 1: "bicicleta", 2: "coche", 3: "moto", 4: "avión", 5: "autobús", 6: "tren",
    7: "camión", 8: "barco", 9: "semáforo", 13: "banco", 14: "pájaro", 15: "gato", 16: "perro",
    17: "caballo", 18: "oveja", 19: "vaca", 20: "elefante", 21: "oso", 22: "cebra", 23: "jirafa",
    24: "mochila", 25: "paraguas", 26: "bolso", 27: "corbata", 28: "maleta", 29: "disco volador",
    30: "esquís", 31: "tabla de snowboard", 32: "pelota", 33: "cometa", 36: "monopatín",
    37: "tabla de surf", 38: "raqueta", 39: "botella", 40: "copa", 41: "taza", 42: "tenedor",
    44: "cuchara", 45: "cuenco", 46: "plátano", 47: "manzana", 48: "bocadillo", 49: "naranja",
    50: "brócoli", 51: "zanahoria", 52: "perrito caliente", 53: "pizza", 54: "rosquilla", 55: "tarta",
    56: "silla", 57: "sofá", 58: "maceta", 59: "cama", 60: "mesa", 62: "televisión", 63: "portátil",
    64: "ratón de ordenador", 65: "mando a distancia", 66: "teclado", 67: "móvil", 68: "microondas",
    69: "horno", 70: "tostadora", 71: "fregadero", 72: "nevera", 73: "libro", 74: "reloj",
    75: "jarrón", 76: "tijeras", 77: "peluche", 78: "secador", 79: "cepillo de dientes",
}
CONTEXT = ("an indoor scene", "an outdoor scene")
VOCABULARY = frozenset(label.lower() for label in PROMPTS) | set(OBJECTS.values()) | {
    "personas", "interior", "al aire libre",
}
REVIEW_LABELS = frozenset("""
    playa mar costa barco piscina río lago puerto olas acantilado arena cascada montaña
    bosque árboles flores jardín palmeras rocas camino parque nieve atardecer nubes
    calle edificios torre fachada estatua iglesia plaza puente castillo monumento fuente
    carretera coche tren avión bicicleta perro gato caballo pájaros peces globos tarta
    velas comida mesa cocina dormitorio aula juguetes interior
""".split()) | {"árbol de navidad", "fuegos artificiales", "parque infantil", "al aire libre"}
_GRAPHICS = {"captura de pantalla", "dibujo", "documento", "pantalla"}


def verify_assets(directory: Path) -> None:
    for name, digest in ASSETS.items():
        file = directory / name
        if not file.is_file():
            raise ValueError(f"Falta {name}. Consulta la guía de catalogación visual.")
        with file.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"El archivo {name} no coincide con la versión verificada.")


def select_objects(logits, boxes) -> tuple[list[str], int]:
    """Require a substantial visible region and a strong independent detector score."""
    import numpy as np

    classes = logits.argmax(axis=1)
    best = logits.max(axis=1)
    found = {}
    people = 0
    for index in np.flatnonzero(best >= math.log(0.75 / 0.25)):
        category = int(classes[index])
        x, y, width, height = boxes[index]
        area = float(width * height)
        if category not in OBJECTS or not (0 <= x <= 1 and 0 <= y <= 1 and 0.006 <= area <= 1.01):
            continue
        if category == 0:
            people += 1
        # Avoid letting a small peripheral object displace a main subject.
        score = float(best[index]) + math.log(area) * 0.4
        found[category] = max(score, found.get(category, -math.inf))
    labels = [OBJECTS[k] if k or people < 2 else "personas" for k in sorted(found, key=found.get, reverse=True)]
    return labels[:4], people


def select_labels(logits, clip, objects=(), people=0, *, monochrome=False) -> list[str]:
    """Keep strong scene labels; require both encoders for lower scoring matches."""
    ranked = sorted(zip(PROMPTS, logits[:-2], clip[:-2], strict=True), key=lambda item: item[1], reverse=True)
    best = float(ranked[0][1])
    strongest_clip = max(clip[:-2])
    scenes = []
    for label, score, cosine in ranked:
        label = label.lower()
        if score < max(-5.0, best - 1.6):
            break
        if score < -2.0 and cosine < max(0.245, strongest_clip - 0.012):
            continue
        if label == "blanco y negro" or (label == "foto de grupo" and people < 3):
            continue
        if label in {"retrato", "primer plano", "autofoto"} and people != 1:
            continue
        if label in {"paseo", "senderismo", "natación", "deporte", "fútbol", "baile", "restaurante"} and not people:
            continue
        if label in {"fiesta", "concierto", "paseo", "baile", "restaurante", "autofoto", "deporte"} and score < 0:
            continue
        scenes.append(label)
        if len(scenes) == 3:
            break
    tags = (["blanco y negro"] if monochrome else []) + scenes + list(objects)
    # A relative indoor/outdoor preference is only useful for photographic scenes.
    if not set(scenes) & _GRAPHICS:
        margin = logits[-1] - logits[-2]
        clip_margin = clip[-1] - clip[-2]
        if margin >= 2.5 and clip_margin >= 0.025 and logits[-1] >= -7:
            tags.append("al aire libre")
        elif margin <= -2.5 and clip_margin <= -0.025 and logits[-2] >= -7:
            tags.append("interior")
    return list(dict.fromkeys(tags))[:6]


def review_label(scores, cosines) -> list[str]:
    """Require independent agreement on the full frame and mirrored inset; otherwise abstain."""
    labels = tuple(PROMPTS)
    rankings = [
        sorted(range(len(labels)), key=row.__getitem__, reverse=True)[:3]
        for row in (*scores, *cosines)
    ]
    if any(labels[order[0]] in _GRAPHICS for order in rankings):
        return []
    best = rankings[0][0]
    label = labels[best].lower()
    if (label in REVIEW_LABELS and all(order[0] == best for order in rankings)
            and all(row[best] >= -6 and row[best] - row[order[1]] >= 0.50
                    for row, order in zip(scores, rankings[:2], strict=True))
            and all(row[best] >= 0.230 and row[best] - row[order[1]] >= 0.006
                    for row, order in zip(cosines, rankings[2:], strict=True))):
        return [label]
    # A relative preference alone is weak evidence, especially for documents and screenshots.
    if any(labels[i] in _GRAPHICS for order in rankings for i in order):
        return []
    for candidate, rival, setting in ((-1, -2, "al aire libre"), (-2, -1, "interior")):
        if (all(row[candidate] >= -9 and row[candidate] - row[rival] >= 3.5 for row in scores)
                and all(row[candidate] >= 0.210 and row[candidate] - row[rival] >= 0.034 for row in cosines)):
            return [setting]
    return []


class SiglipTagger:
    def __init__(self, directory: Path, threads: int = 3, *, cuda: bool = False):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        verify_assets(directory)
        tokenizer = Tokenizer.from_file(str(directory / "siglip-base/tokenizer.json"))
        # This checkpoint pads with EOS, even though its vocabulary includes <pad>.
        tokenizer.enable_padding(length=64, pad_id=tokenizer.token_to_id("</s>"), pad_token="</s>")
        tokenizer.enable_truncation(max_length=64)
        phrases = [*PROMPTS.values(), *CONTEXT]
        texts = tokenizer.encode_batch([f"this is a photo of {phrase.lower()}." for phrase in phrases])
        inputs = np.asarray([text.ids for text in texts], dtype=np.int64)
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        providers = ["CPUExecutionProvider"]
        clip_tokenizer = Tokenizer.from_file(str(directory / "clip/tokenizer.json"))
        clip_tokenizer.enable_padding(pad_id=49407, pad_token="<|endoftext|>")
        tokens = clip_tokenizer.encode_batch([f"a photo of {phrase.lower()}." for phrase in phrases])
        encoder = ort.InferenceSession(str(directory / "clip/text_model.onnx"), options, providers=providers)
        codes, = encoder.run(["text_embeds"], {"input_ids": np.asarray([t.ids for t in tokens], dtype=np.int64)})
        self.clip_text = (codes / np.linalg.norm(codes, axis=1, keepdims=True)).T
        del encoder
        if cuda:
            providers.insert(0, ("CUDAExecutionProvider", {
                "arena_extend_strategy": "kSameAsRequested", "cudnn_conv_algo_search": "HEURISTIC",
            }))
        self.model = ort.InferenceSession(str(directory / "siglip-base/model.onnx"), options, providers=providers)
        self.detector = ort.InferenceSession(str(directory / "rtdetr/model.onnx"), options, providers=providers)
        self.clip = ort.InferenceSession(str(directory / "clip/vision_model.onnx"), options, providers=providers)
        if cuda and any("CUDAExecutionProvider" not in m.get_providers() for m in (self.model, self.detector, self.clip)):
            raise ValueError("No se pudo activar la GPU para todos los modelos.")
        # Derive the checkpoint's learned scale and bias once, using synthetic pixels.
        # Subsequent pages only need the image encoder and cached text vectors.
        self.input_ids = inputs[:1]
        def encode(ids):
            return self.model.run(["logits_per_image", "text_embeds", "image_embeds"], {
                "pixel_values": np.zeros((1, 3, 224, 224), dtype=np.float32), "input_ids": ids,
            })

        pages = [encode(inputs[start:start + 16]) for start in range(0, len(inputs), 16)]
        scores = np.concatenate([page[0] for page in pages], axis=1)
        text = np.concatenate([page[1] for page in pages])
        image = pages[0][2]
        dots = image @ text.T
        self.scale, self.bias = np.polyfit(dots.ravel(), scores.ravel(), 1)
        if not np.allclose(dots * self.scale + self.bias, scores, atol=1e-4):
            raise ValueError("No se pudo verificar la escala de SigLIP.")
        self.text = text.T

    @staticmethod
    def _pixels(preview: bytes):
        import numpy as np
        from PIL import Image, ImageOps

        with Image.open(BytesIO(preview), formats=("JPEG",)) as image:
            if max(image.size) > 480 or len(preview) > 192 * 1024:
                raise ValueError("La imagen recibida excede el límite de la vista previa.")
            image = image.convert("RGB")
            scene = image.resize((224, 224), Image.Resampling.BICUBIC)
            crop = ImageOps.fit(image, (224, 224), method=Image.Resampling.BICUBIC)
            clip = np.asarray(crop, dtype=np.float32) / 255
            clip -= [0.48145466, 0.4578275, 0.40821073]
            clip /= [0.26862954, 0.26130258, 0.27577711]
            detection = image.resize((640, 640), Image.Resampling.BILINEAR)
            color = np.asarray(scene, dtype=np.float32)
            monochrome = np.max(np.ptp(color, axis=-1)) <= 2 and np.std(color) > 15
            return ((color / 127.5 - 1).transpose(2, 0, 1), clip.transpose(2, 0, 1),
                    (np.asarray(detection, dtype=np.float32) / 255).transpose(2, 0, 1), monochrome)

    def _scores(self, scenes, crops):
        import numpy as np

        vectors, = self.model.run(["image_embeds"], {"pixel_values": scenes, "input_ids": self.input_ids})
        scores = (vectors @ self.text) * self.scale + self.bias
        second, = self.clip.run(["image_embeds"], {"pixel_values": crops})
        similarities = (second / np.linalg.norm(second, axis=1, keepdims=True)) @ self.clip_text
        if (scores.shape != (len(scenes), len(PROMPTS) + 2) or similarities.shape != scores.shape
                or not np.isfinite(scores).all() or not np.isfinite(similarities).all()):
            raise ValueError("Respuesta inesperada de los modelos de escenas.")
        return scores, similarities

    def review(self, previews: list[bytes]) -> list[list[str]]:
        import numpy as np
        from PIL import Image, ImageOps

        if not 1 <= len(previews) <= 8:
            raise ValueError("El lote debe contener de una a ocho fotos.")
        results = [[] for _ in previews]
        accepted, views = [], []
        for index, preview in enumerate(previews):
            with Image.open(BytesIO(preview), formats=("JPEG",)) as image:
                if max(image.size) > 480 or len(preview) > 192 * 1024:
                    raise ValueError("La imagen recibida excede el límite de la vista previa.")
                if min(image.size) < 96 or max(image.size) > 2 * min(image.size):
                    continue
                rgb = image.convert("RGB")
                if np.std(np.asarray(rgb.convert("L"))) < 8:
                    continue
                dx, dy = int(0.09 * rgb.width), int(0.09 * rgb.height)
                inset = rgb.crop((dx, dy, rgb.width - dx, rgb.height - dy))
                for view in (rgb, ImageOps.mirror(inset)):
                    views.append(np.asarray(view.resize((224, 224), Image.Resampling.BICUBIC), np.float32))
                accepted.append(index)
        if views:
            # Compare exactly the same regions with both encoders.
            pixels = np.stack(views)
            clip = pixels / 255
            clip -= [0.48145466, 0.4578275, 0.40821073]
            clip /= [0.26862954, 0.26130258, 0.27577711]
            scores, cosines = self._scores((pixels / 127.5 - 1).transpose(0, 3, 1, 2), clip.transpose(0, 3, 1, 2))
            for start, index in zip(range(0, len(views), 2), accepted, strict=True):
                results[index] = review_label(scores[start:start+2], cosines[start:start+2])
        return results

    def classify(self, previews: list[bytes]) -> list[list[str]]:
        import numpy as np

        if not 1 <= len(previews) <= 8:
            raise ValueError("El lote debe contener de una a ocho fotos.")
        scenes, crops, objects, monochrome = zip(*(self._pixels(preview) for preview in previews))
        scores, similarities = self._scores(np.stack(scenes), np.stack(crops))
        logits, boxes = self.detector.run(["logits", "pred_boxes"], {"pixel_values": np.stack(objects)})
        if (logits.shape != (len(previews), 300, 80)
                or boxes.shape != (len(previews), 300, 4)
                or not all(np.isfinite(values).all() for values in (logits, boxes))):
            raise ValueError("Respuesta inesperada del modelo.")
        return [
            select_labels(row, cosines, *select_objects(detections, areas), monochrome=gray)
            for row, cosines, detections, areas, gray in zip(scores, similarities, logits, boxes, monochrome, strict=True)
        ]
