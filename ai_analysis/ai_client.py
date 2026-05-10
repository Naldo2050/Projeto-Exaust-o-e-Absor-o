import openai
from groq import Groq

from ai_analysis.prompt_builder import InstitutionalPromptBuilder
from config.settings import settings
from utils.logger import setup_logger

logger = setup_logger("ai")


class AIAnalysisClient:
    """
    Client for optional AI institutional analysis.
    """

    def __init__(self):
        self.provider = settings.AI_PROVIDER
        self.model = settings.AI_MODEL
        self.prompt_builder = InstitutionalPromptBuilder()

        if self.provider == "groq":
            self.client = Groq(api_key=settings.GROQ_API_KEY, timeout=60.0)
        else:
            self.client = openai.OpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=getattr(settings, "OPENAI_BASE_URL", None) or None,
                timeout=60.0,
            )

        logger.info("AI client connected - provider=%s model=%s", self.provider, self.model)

    def _create_chat_completion(self, messages: list[dict], temperature: float, max_tokens: int):
        if self.provider == "groq":
            return self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                top_p=1,
                stream=False,
                stop=None,
            )

        return self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    def analyze_report(self, report: dict) -> str:
        """
        Send the report for AI analysis.
        """
        logger.info("Sending report to AI analysis")
        prompt = self.prompt_builder.build_analysis_prompt(report)
        estimated_tokens = (
            len(InstitutionalPromptBuilder.SYSTEM_PROMPT) + len(prompt)
        ) // 4
        if estimated_tokens > settings.AI_MAX_TOKENS * 0.8:
            logger.warning(
                "AI prompt may be large for configured max tokens: ~%s tokens, AI_MAX_TOKENS=%s",
                estimated_tokens,
                settings.AI_MAX_TOKENS,
            )
        messages = [
            {
                "role": "system",
                "content": InstitutionalPromptBuilder.SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": prompt,
            },
        ]

        try:
            response = self._create_chat_completion(
                messages=messages,
                temperature=0.3,
                max_tokens=settings.AI_MAX_TOKENS,
            )

            analysis = response.choices[0].message.content
            logger.info("AI analysis received")
            return analysis

        except Exception as exc:
            logger.error("AI analysis failed: %s", exc, exc_info=True)
            return f"AI analysis error: {exc}"

    def quick_signal_alert(self, signal_type: str, data: dict) -> str:
        prompt = self.prompt_builder.build_quick_alert_prompt(signal_type, data)
        messages = [
            {
                "role": "system",
                "content": InstitutionalPromptBuilder.SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": prompt,
            },
        ]

        try:
            response = self._create_chat_completion(
                messages=messages,
                temperature=0.2,
                max_tokens=1000,
            )
            return response.choices[0].message.content

        except Exception as exc:
            logger.error("Quick AI alert failed: %s", exc, exc_info=True)
            return f"AI alert error: {exc}"
