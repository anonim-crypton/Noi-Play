from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Optional

import httpx

from config import Settings, get_settings

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class StoryNode:
    """Structured interactive quest chapter returned by AI or offline fallback."""

    scene: str
    choices: list[str]
    is_ending: bool = False
    ending_type: str = ""  # "good", "tragic", "secret", or ""


class AIService:
    """Async LLM client for Interaktiv Kvest with strict JSON parsing and offline fallback."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.llm_api_key and self.settings.llm_api_key.strip())

    async def generate_quest_chapter(
        self,
        genre: str,
        chapter_num: int,
        max_chapters: int,
        history: list[dict[str, str]],
    ) -> Optional[StoryNode]:
        """
        Generate the next quest chapter in vivid Uzbek via OpenAI-compatible chat completions API.
        Returns None on missing API key, timeout, or invalid JSON so caller can seamlessly use offline stories.
        """
        if not self.is_configured:
            return None

        is_final = chapter_num >= max_chapters
        system_prompt = (
            "Sen o'zbek tilida (lotin alifbosida) interaktiv matnli kvest yozuvchi mohir ssenaristisan. "
            "Har bir javobing FAQAT yaroqli JSON formatida bo'lishi shart, hech qanday qo'shimcha matn yoki markdown belgisiz. "
            'JSON tuzilishi: {"scene": "qiziqarli sahna matni (2-4 gap)", '
            '"choices": ["1-tanlov", "2-tanlov", "3-tanlov"], '
            '"is_ending": false, "ending_type": ""}. '
            "Oxirgi bobda is_ending=true, choices=[], ending_type esa 'good', 'tragic' yoki 'secret' bo'lsin."
        )

        history_text = "\n".join(
            f"{idx}. Sahna: {h['scene']} | Tanlangan yo'l: {h['choice']}"
            for idx, h in enumerate(history, start=1)
        )
        user_prompt = (
            f"Janr: {genre}\n"
            f"Bob: {chapter_num}/{max_chapters}\n"
            f"Oldingi voqealar:\n{history_text or 'Hikoya endi boshlanmoqda.'}\n"
        )
        if is_final:
            user_prompt += (
                "Bu YAKUNIY bob! Oldingi tanlovlarga mos kutilmagan va ta'sirli final yoz. "
                "is_ending=true va choices=[] qilib qaytar."
            )
        else:
            user_prompt += (
                "Qiziqarli va xavfli davomini yoz hamda 3 ta keskin tanlov varianti ber."
            )

        url = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.settings.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.85,
            "max_tokens": 500,
        }

        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()

            content = data["choices"][0]["message"]["content"].strip()
            if content.startswith("```"):
                lines = content.splitlines()
                content = "\n".join(
                    line for line in lines if not line.strip().startswith("```")
                ).strip()

            parsed = json.loads(content)
            scene = str(parsed.get("scene", "")).strip()
            raw_choices = parsed.get("choices", [])
            is_ending = bool(parsed.get("is_ending", is_final))
            ending_type = str(parsed.get("ending_type", "")).strip()

            if not scene:
                return None

            choices = [str(c).strip() for c in raw_choices if str(c).strip()][:4]
            if not is_ending and len(choices) < 2:
                return None
            if is_ending:
                choices = []

            return StoryNode(
                scene=scene,
                choices=choices,
                is_ending=is_ending,
                ending_type=ending_type or ("good" if is_ending else ""),
            )
        except Exception as exc:
            logger.warning("AI quest generation failed, falling back to offline story: %s", exc)
            return None
