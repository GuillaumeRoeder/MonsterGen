"""
Client API distante (compatible OpenAI/Mistral) pour MonsterGen.

Alternative au modèle local : envoie les prompts à un endpoint
de chat completions (Mistral AI, OpenAI, serveur local compatible, etc.).
"""

import base64
from typing import Optional

import requests

from config.config_manager import config_manager


class APIConfigError(RuntimeError):
    """La configuration API est incomplète."""


class APIClient:
    """Client pour une API de chat completions compatible OpenAI."""

    def reload_config(self):
        """Recharge la configuration API depuis le gestionnaire."""
        self.api_key = config_manager.get_api_key()
        self.endpoint = config_manager.get_api_endpoint()
        self.model = config_manager.get_api_model()

    def is_configured(self) -> bool:
        """L'API est-elle prête à être utilisée ?"""
        return bool(config_manager.get_api_key() and config_manager.get_api_endpoint())

    def _check_config(self) -> None:
        """Vérifie que la clé et l'endpoint API sont renseignés."""
        self.reload_config()
        if not self.api_key:
            raise APIConfigError(
                "Aucune clé API configurée. "
                "Fichier > Configuration > mode API, puis renseignez la clé."
            )
        if not self.endpoint:
            raise APIConfigError("Aucun endpoint API configuré.")

    def _chat(self, messages: list, max_tokens: int, temperature: float,
              timeout: int = 60) -> str:
        """Envoie une liste de messages à l'endpoint de chat completions."""
        self._check_config()
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        try:
            response = requests.post(self.endpoint, headers=headers, json=payload, timeout=timeout)
            response.raise_for_status()
            result = response.json()
            if "choices" in result and len(result["choices"]) > 0:
                return result["choices"][0]["message"]["content"].strip()
            raise APIConfigError("Réponse API inattendue (aucun choix retourné).")
        except requests.exceptions.RequestException as e:
            raise APIConfigError(f"Erreur API : {e}")

    def generate(self, prompt: str, max_tokens: int = 400,
                 temperature: float = 0.7,
                 system_prompt: Optional[str] = None) -> str:
        """Génère du texte via l'API distante."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return self._chat(messages, max_tokens=max_tokens, temperature=temperature)

    def generate_with_image(self, image_bytes: bytes, mime_type: str,
                            prompt: str, max_tokens: int = 1800,
                            temperature: float = 0.2,
                            system_prompt: Optional[str] = None) -> str:
        """Génère du texte à partir d'une image via l'API distante.

        Nécessite un modèle « vision » côté serveur (ex. pixtral-latest) :
        l'image est envoyée en base64 dans un contenu multimodal
        (data URI) conforme au format chat completions.
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        b64 = base64.b64encode(image_bytes).decode("ascii")
        messages.append({
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                },
            ],
        })
        return self._chat(messages, max_tokens=max_tokens,
                          temperature=temperature, timeout=180)


# Instance globale
api_client = APIClient()
