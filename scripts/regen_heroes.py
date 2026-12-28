# -*- coding: utf-8 -*-
"""기존 자동발행 히어로 이미지가 전부 똑같아서, 주제별로 다른 장면으로 재생성한다.
브랜드 마스코트(돋보기 든 소주잔 + 맥주잔)와 3D 클레이·순백 스튜디오 스타일은 유지하되,
글 주제에 맞는 서로 다른 포즈·소품·구도로 뽑는다. char-ref.png를 레퍼런스로 넣어 캐릭터 일관성 유지.
GEMINI_API_KEY 필요. 로컬에서 1회성 실행용.
"""
import os, pathlib
from google import genai
from google.genai import types
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
BLOG = ROOT / "blog"
REF = Image.open(ROOT / "scripts" / "char-ref.png")

BASE = (
  "Cute 3D clay-render illustration, clean minimal editorial brand style. "
  "Feature the two brand mascot characters from the reference image: "
  "a clear glass soju-cup character holding a golden-rimmed magnifying glass, "
  "and a frothy golden beer-mug character with a handle. "
  "Keep their character design, proportions, colors and friendly happy faces consistent with the reference, "
  "but give them a clearly NEW pose and composition for this specific scene. "
  "Background: pure seamless off-white (#FAF8FC) studio backdrop, soft even studio lighting, subtle soft floor shadow. "
  "STRICTLY NO realistic warehouse, NO shelves or racks, NO real human people, NO photographic room, "
  "NO text, letters, numbers or price tags anywhere. Warm consistent 3D clay render, clean product-hero look. "
)

# 글 슬러그 -> 파일명, 그 글만의 장면(서로 확실히 다르게)
SCENES = {
  "post1-hero.png": (
    "Scene: the soju-cup mascot leans forward and peers through its magnifying glass at a neat row of "
    "several small cardboard boxes of green soju and brown beer bottles lined up left to right, "
    "carefully choosing the best one, while the beer-mug mascot points helpfully at the chosen box. "
    "A single small map pin prop floats above to suggest finding a local supplier. "
    "Composition: characters on the right, the row of candidate boxes sweeping across the lower left."
  ),
  "bar-restaurant-opening-liquor-hero.png": (
    "Scene: grand-opening day of a brand-new restaurant. The two mascots stand proudly behind a simple "
    "clean counter receiving their very first liquor delivery, a tall neat stack of unopened cardboard boxes "
    "beside them and a small clipboard checklist prop in the soju-cup's hand. A simple festive ribbon garland "
    "arcs overhead (no text). Cheerful fresh-start mood. Composition: characters centered behind the counter, "
    "box stack on the right."
  ),
  "change-liquor-supplier-hero.png": (
    "Scene: switching suppliers. A clay balance scale stands between the two mascots with a green soju bottle "
    "on the left pan and a brown beer bottle on the right pan. One old worn cardboard box is being nudged away "
    "to the far left while a fresh new box arrives from the right with a small curved swap-arrow of motion. "
    "The mascots look thoughtful but happy as they compare. Composition: balance scale as the clear centerpiece."
  ),
  "liquor-wholesale-price-differ-hero.png": (
    "Scene: comparing wholesale prices. The soju-cup mascot holds its magnifying glass over three bottles of "
    "clearly different heights lined up by size, while the beer-mug mascot gestures at small stacks of plain "
    "round gold clay coins (absolutely no numbers on them). A balance scale with a coin stack on one side and a "
    "bottle on the other sits nearby. Studying why the same drink costs differently. "
    "Composition: the three different-sized bottles across the center, coins in the lower foreground."
  ),
}

IMAGE_MODELS = ["gemini-3-pro-image-preview", "gemini-3-pro-image", "gemini-3.1-flash-image", "gemini-2.5-flash-image"]

def main():
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    for fname, scene in SCENES.items():
        out = BLOG / fname
        prompt = BASE + scene
        saved = False
        last = None
        for m in IMAGE_MODELS:
            try:
                r = client.models.generate_content(
                    model=m, contents=[prompt, REF],
                    config=types.GenerateContentConfig(
                        response_modalities=["TEXT", "IMAGE"],
                        image_config=types.ImageConfig(aspect_ratio="3:2", image_size="2K")))
                for part in r.parts:
                    if getattr(part, "inline_data", None):
                        part.as_image().save(out)
                        print(f"OK  {fname}  (model={m})")
                        saved = True
                        break
                if saved:
                    break
                last = RuntimeError(f"{m}: 이미지 파트 없음")
            except Exception as e:
                last = e
        if not saved:
            print(f"FAIL {fname}: {last}")

if __name__ == "__main__":
    main()
