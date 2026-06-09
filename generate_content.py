#!/usr/bin/env python3
"""
DODO — Otomatik haftalık içerik üretimi.

Bu betik, repodaki stories.json dosyasına yeni, çocuk dostu ve öğretici
Türkçe hikâyeler ekler ve manifest.json sürümünü artırır. GitHub Actions
tarafından haftalık çalıştırılır; uygulama yeni sürümü otomatik indirir.

Yalnızca HİKÂYE üretir (öğretici metin + çoktan seçmeli anlama soruları).
Matematik/kelime gibi "tek doğru cevaplı" içerikler doğruluk riski taşıdığı
için otomatik üretilmez; onlar elle eklenir.

Gerekli ortam değişkeni: ANTHROPIC_API_KEY
İsteğe bağlı: STORY_COUNT (varsayılan 3)
"""

import json
import os
import re
import sys
from pathlib import Path
from typing import List

import anthropic
from pydantic import BaseModel

ROOT = Path(__file__).parent
STORIES_PATH = ROOT / "stories.json"
MANIFEST_PATH = ROOT / "manifest.json"

MODEL = "claude-opus-4-8"
STORY_COUNT = int(os.environ.get("STORY_COUNT", "3"))

# Kapak için izin verilen SF Symbol'ler (uygulamada güvenle gösterilir).
ALLOWED_SYMBOLS = [
    "book.fill", "leaf.fill", "pawprint.fill", "tortoise.fill", "hare.fill",
    "bird.fill", "fish.fill", "ant.fill", "ladybug.fill", "tree",
    "cloud.sun.fill", "sun.max.fill", "moon.stars.fill", "snowflake", "drop.fill",
    "flame.fill", "star.fill", "heart.fill", "lightbulb.fill",
    "globe.europe.africa.fill", "map.fill", "house.fill", "building.2.fill",
    "cart.fill", "gift.fill", "paintbrush.fill", "music.note", "figure.walk",
    "sportscourt.fill", "carrot.fill", "fork.knife", "cup.and.saucer.fill",
    "sailboat.fill", "airplane", "car.fill", "bicycle", "train.side.front.car",
]


# MARK: - Yapay zekânın döndüreceği yapı (structured output)

class GenQuestion(BaseModel):
    text: str
    options: List[str]
    correctOptionIndex: int
    hint: str
    explanation: str


class GenStory(BaseModel):
    title: str
    gradeLevel: int          # 2 veya 3
    theme: str
    coverSymbol: str
    text: str                # paragraflar \n\n ile ayrılır
    questions: List[GenQuestion]


class GenBatch(BaseModel):
    stories: List[GenStory]


def load_stories() -> list:
    if STORIES_PATH.exists():
        return json.loads(STORIES_PATH.read_text(encoding="utf-8"))
    return []


def next_gen_index(stories: list) -> int:
    """Var olan 'story_gen_NNNN' kimliklerinin en büyüğünden bir fazlası."""
    mx = 0
    for s in stories:
        m = re.match(r"story_gen_(\d+)", s.get("id", ""))
        if m:
            mx = max(mx, int(m.group(1)))
    return mx + 1


def build_prompt(existing_titles: list, count: int) -> str:
    titles = "\n".join(f"- {t}" for t in existing_titles[-120:])
    return f"""Sen ilkokul 2. ve 3. sınıf çocukları için Türkçe eğitim içeriği yazan bir uzmansın.
Doruk adında bir çocuk için {count} adet YENİ, öğretici ve çocuk dostu Türkçe hikâye üret.

Kurallar:
- Hikâyeler kısa (yaklaşık 120-180 kelime), akıcı ve yaşa uygun olsun. Paragrafları \\n\\n ile ayır.
- Her hikâye öğretici bir değer ya da bilgi taşısın (bilim, doğa, arkadaşlık, dürüstlük, paylaşmak,
  sağlık, mevsimler, hayvanlar, uzay, geri dönüşüm gibi).
- ÇOK ÖNEMLİ: Tüm metinde Türkçe karakterleri DOĞRU kullan (ç, ğ, ı, İ, ö, ş, ü, â). Asla
  "gunes/güneş", "icin/için", "cocuk/çocuk" gibi Türkçe harfsiz yazma. Yazım ve noktalama kusursuz olsun.
- İçerik tamamen güvenli olmalı: korku, şiddet, ölüm, marka, siyaset, din yok.
- Her hikâye için tam olarak 4 anlama sorusu yaz. Her soruda tam 4 seçenek olsun; correctOptionIndex
  doğru seçeneğin 0 tabanlı sırası olsun. Sorular hikâyeden cevaplanabilsin; ipucu (hint) ve
  kısa açıklama (explanation) ekle.
- gradeLevel yalnızca 2 veya 3 olabilir.
- coverSymbol şu listeden EN UYGUN olanı seç (yalnızca bu değerlerden biri): {", ".join(ALLOWED_SYMBOLS)}
- Başlıklar özgün olsun. Aşağıdaki MEVCUT başlıkları TEKRARLAMA:
{titles}

Yalnızca istenen yapıda çıktı ver."""


def normalize(gen: GenStory, story_id: str) -> dict | None:
    """Üretileni doğrular ve uygulamanın beklediği biçime çevirir. Geçersizse None."""
    grade = gen.gradeLevel if gen.gradeLevel in (2, 3) else 2
    symbol = gen.coverSymbol if gen.coverSymbol in ALLOWED_SYMBOLS else "book.fill"

    questions = []
    for i, q in enumerate(gen.questions, start=1):
        opts = [o.strip() for o in q.options if o and o.strip()]
        if len(opts) != 4:
            continue
        if not (0 <= q.correctOptionIndex < 4):
            continue
        questions.append({
            "id": f"{story_id}_q{i}",
            "text": q.text.strip(),
            "options": opts,
            "correctOptionIndex": q.correctOptionIndex,
            "hint": q.hint.strip(),
            "explanation": q.explanation.strip(),
            "points": 5,
        })

    if len(questions) < 3 or not gen.text.strip() or not gen.title.strip():
        return None

    return {
        "id": story_id,
        "title": gen.title.strip(),
        "gradeLevel": grade,
        "theme": gen.theme.strip() or "Öğretici",
        "coverSymbol": symbol,
        "completionPoints": 10,
        "text": gen.text.strip(),
        "questions": questions,
    }


def bump_manifest():
    if MANIFEST_PATH.exists():
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    else:
        manifest = {"version": 0, "files": []}
    manifest["version"] = int(manifest.get("version", 0)) + 1
    files = set(manifest.get("files", []))
    files.add("stories.json")
    manifest["files"] = sorted(files)
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest["version"]


def main():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("HATA: ANTHROPIC_API_KEY ayarlı değil.", file=sys.stderr)
        sys.exit(1)

    stories = load_stories()
    existing_titles = [s.get("title", "") for s in stories]
    start_index = next_gen_index(stories)

    client = anthropic.Anthropic()
    print(f"{STORY_COUNT} yeni hikâye isteniyor (model: {MODEL})...")

    response = client.messages.parse(
        model=MODEL,
        max_tokens=12000,
        thinking={"type": "adaptive"},
        messages=[{"role": "user", "content": build_prompt(existing_titles, STORY_COUNT)}],
        output_format=GenBatch,
    )

    batch = response.parsed_output
    if batch is None:
        print("HATA: Yapay zekâ geçerli çıktı üretmedi.", file=sys.stderr)
        sys.exit(1)

    added = 0
    for offset, gen in enumerate(batch.stories):
        story_id = f"story_gen_{start_index + offset:04d}"
        story = normalize(gen, story_id)
        if story is None:
            print(f"  atlandı (geçersiz): {gen.title!r}")
            continue
        stories.append(story)
        added += 1
        print(f"  eklendi: {story['id']} — {story['title']}")

    if added == 0:
        print("Geçerli yeni hikâye üretilmedi; değişiklik yok.")
        return

    STORIES_PATH.write_text(
        json.dumps(stories, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    version = bump_manifest()
    print(f"Tamamlandı: {added} hikâye eklendi. Toplam {len(stories)}. Manifest sürümü: {version}")


if __name__ == "__main__":
    main()
