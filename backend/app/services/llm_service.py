"""LLM service - Provider-agnostic AI operations."""

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Literal, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def get_default_provider() -> str:
    """Get the default LLM provider based on configuration."""
    return settings.resolved_default_provider

# Provider pricing per 1M tokens (input, output)
# Update these as pricing changes
PROVIDER_PRICING = {
    "ollama": {
        # Local models - free
        "qwen3-vl:30b": {"input": 0.0, "output": 0.0},  # Vision/OCR capable (default)
        "glm-4.7-flash:bf16": {"input": 0.0, "output": 0.0},
        "llama3:70b": {"input": 0.0, "output": 0.0},
        "llama3:8b": {"input": 0.0, "output": 0.0},
        "qwen3-vl": {"input": 0.0, "output": 0.0},
        "mixtral": {"input": 0.0, "output": 0.0},
        "deepseek-r1": {"input": 0.0, "output": 0.0},
        "gemma2": {"input": 0.0, "output": 0.0},
    },

    "google": {
        "gemini-2.0-flash": {"input": 0.1, "output": 0.4},
        "gemini-1.5-pro": {"input": 1.25, "output": 5.0},
        "gemini-1.5-flash": {"input": 0.075, "output": 0.3},
    },
    "openai": {
        "gpt-4o": {"input": 5.0, "output": 15.0},
        "gpt-4o-mini": {"input": 0.15, "output": 0.6},
        "gpt-4-turbo": {"input": 10.0, "output": 30.0},
    },
    "moonshot": {
        "moonshot-v1-8k": {"input": 6.0, "output": 6.0},
        "moonshot-v1-32k": {"input": 12.0, "output": 12.0},
        "moonshot-v1-128k": {"input": 24.0, "output": 24.0},
    },
    "anthropic": {
        "claude-3-5-sonnet-20241022": {"input": 3.0, "output": 15.0},
        "claude-3-haiku-20240307": {"input": 0.25, "output": 1.25},
    },
}



class BaseLLMProvider(ABC):
    """Abstract base class for LLM providers."""
    
    def __init__(self, api_key: str, base_url: Optional[str] = None):
        self.api_key = api_key
        self.base_url = base_url
    
    @abstractmethod
    async def complete(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        """Complete a prompt and return response with cost info."""
        pass
    
    @abstractmethod
    async def chat(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        """Chat completion with message history."""
        pass
    
    def calculate_cost(self, provider: str, model: str, input_tokens: int, output_tokens: int) -> Dict[str, float]:
        """Calculate cost based on provider pricing."""
        pricing = PROVIDER_PRICING.get(provider, {}).get(model, {"input": 0.0, "output": 0.0})
        
        # Pricing is per 1M tokens
        input_cost = (input_tokens / 1_000_000) * pricing["input"]
        output_cost = (output_tokens / 1_000_000) * pricing["output"]
        
        return {
            "input_cost": round(input_cost, 6),
            "output_cost": round(output_cost, 6),
            "total_cost": round(input_cost + output_cost, 6),
        }


class OpenAIProvider(BaseLLMProvider):
    """OpenAI API provider."""
    
    def __init__(self, api_key: str):
        super().__init__(api_key)
        try:
            from openai import AsyncOpenAI
            self.client = AsyncOpenAI(api_key=api_key)
        except ImportError:
            raise ImportError("OpenAI package not installed. Run: pip install openai")
    
    async def complete(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        logger.info(f"Moonshot API call: model={model}, base_url={self.client.base_url}")
        logger.info(f"Using API key: {self.client.api_key[:15]}...{self.client.api_key[-10:]}")
        try:
            response = await self.client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            
            content = response.choices[0].message.content
            usage = response.usage
            
            return {
                "content": content,
                "input_tokens": usage.prompt_tokens,
                "output_tokens": usage.completion_tokens,
                "total_tokens": usage.total_tokens,
            }
        except Exception as e:
            logger.error(f"Moonshot API error: {e}")
            logger.error(f"Request details: model={model}, prompt_length={len(prompt)}")
            raise
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        response = await self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        content = response.choices[0].message.content
        usage = response.usage
        
        return {
            "content": content,
            "input_tokens": usage.prompt_tokens,
            "output_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens,
        }


class MoonshotProvider(BaseLLMProvider):
    """Moonshot AI (Kimi) API provider."""
    
    BASE_URL = "https://api.moonshot.cn/v1"
    
    def __init__(self, api_key: str):
        super().__init__(api_key, self.BASE_URL)
        try:
            from openai import AsyncOpenAI
            # Log key info for debugging (don't log full key)
            logger.info(f"Initializing Moonshot with key: {api_key[:15]}...{api_key[-10:]} (len={len(api_key)})")
            # Moonshot uses OpenAI-compatible API
            self.client = AsyncOpenAI(
                api_key=api_key,
                base_url=self.BASE_URL,
            )
        except ImportError:
            raise ImportError("OpenAI package not installed. Run: pip install openai")
    
    async def complete(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        response = await self.client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        content = response.choices[0].message.content
        usage = response.usage
        
        return {
            "content": content,
            "input_tokens": usage.prompt_tokens,
            "output_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens,
        }
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        response = await self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        content = response.choices[0].message.content
        usage = response.usage
        
        return {
            "content": content,
            "input_tokens": usage.prompt_tokens,
            "output_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens,
        }


class AnthropicProvider(BaseLLMProvider):
    """Anthropic Claude API provider."""
    
    def __init__(self, api_key: str):
        super().__init__(api_key)
        try:
            import anthropic
            self.client = anthropic.AsyncAnthropic(api_key=api_key)
        except ImportError:
            raise ImportError("Anthropic package not installed. Run: pip install anthropic")
    
    async def complete(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        response = await self.client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            messages=[{"role": "user", "content": prompt}],
        )
        
        content = response.content[0].text
        
        return {
            "content": content,
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
            "total_tokens": response.usage.input_tokens + response.usage.output_tokens,
        }
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        response = await self.client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            messages=messages,
        )
        
        content = response.content[0].text
        
        return {
            "content": content,
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
            "total_tokens": response.usage.input_tokens + response.usage.output_tokens,
        }


class OllamaProvider(BaseLLMProvider):
    """Ollama local LLM provider."""
    
    def __init__(self, base_url: str):
        super().__init__(api_key="", base_url=base_url)
        try:
            import httpx
            self.client = httpx.AsyncClient(base_url=base_url, timeout=120.0)
            logger.info(f"Initializing Ollama with base_url: {base_url}")
        except ImportError:
            raise ImportError("httpx package not installed. Run: pip install httpx")
    
    async def complete(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        logger.info(f"Ollama API call: model={model}, base_url={self.base_url}")
        try:
            response = await self.client.post(
                "/api/chat",
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "stream": False,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens,
                    },
                },
            )
            response.raise_for_status()
            data = response.json()
            
            content = data.get("message", {}).get("content", "")
            # Ollama may not always return token counts, estimate if missing
            prompt_tokens = data.get("prompt_eval_count", len(prompt) // 4)
            completion_tokens = data.get("eval_count", len(content) // 4)
            
            return {
                "content": content,
                "input_tokens": prompt_tokens,
                "output_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            }
        except Exception as e:
            logger.error(f"Ollama API error: {e}")
            raise
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        try:
            response = await self.client.post(
                "/api/chat",
                json={
                    "model": model,
                    "messages": messages,
                    "stream": False,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens,
                    },
                },
            )
            response.raise_for_status()
            data = response.json()
            
            content = data.get("message", {}).get("content", "")
            prompt_tokens = data.get("prompt_eval_count", 0)
            completion_tokens = data.get("eval_count", len(content) // 4)
            
            return {
                "content": content,
                "input_tokens": prompt_tokens,
                "output_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            }
        except Exception as e:
            logger.error(f"Ollama API error: {e}")
            raise


class GoogleProvider(BaseLLMProvider):
    """Google Gemini API provider."""
    
    def __init__(self, api_key: str):
        super().__init__(api_key)
        try:
            from google import genai
            self.client = genai.Client(api_key=api_key)
            logger.info(f"Initializing Google Gemini with key: {api_key[:10]}...{api_key[-5:]}")
        except ImportError:
            raise ImportError("google-genai package not installed. Run: pip install google-genai")
    
    async def complete(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        logger.info(f"Google API call: model={model}")
        try:
            from google.genai import types
            
            response = await self.client.aio.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
            )
            
            content = response.text
            # Google provides usage metadata
            usage = response.usage_metadata
            input_tokens = usage.prompt_token_count if usage else len(prompt) // 4
            output_tokens = usage.candidates_token_count if usage else len(content) // 4
            
            return {
                "content": content,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
            }
        except Exception as e:
            logger.error(f"Google API error: {e}")
            raise
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        try:
            from google.genai import types
            
            # Convert messages to Google format
            contents = []
            for msg in messages:
                role = "user" if msg["role"] == "user" else "model"
                contents.append(types.Content(role=role, parts=[types.Part(text=msg["content"])]))
            
            response = await self.client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
            )
            
            content = response.text
            usage = response.usage_metadata
            input_tokens = usage.prompt_token_count if usage else 0
            output_tokens = usage.candidates_token_count if usage else len(content) // 4
            
            return {
                "content": content,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
            }
        except Exception as e:
            logger.error(f"Google API error: {e}")
            raise


class LLMService:
    """Provider-agnostic LLM service."""

    
    # Provider configuration
    PROVIDERS = {
        "ollama": OllamaProvider,
        "google": GoogleProvider,
        "openai": OpenAIProvider,
        "moonshot": MoonshotProvider,
        "anthropic": AnthropicProvider,
    }
    
    # Default models per provider
    DEFAULT_MODELS = {
        "ollama": "qwen3-vl:30b",  # Primary: vision/OCR capable

        "google": "gemini-2.0-flash",
        "openai": "gpt-4o",
        "moonshot": "moonshot-v1-32k",
        "anthropic": "claude-3-5-sonnet-20241022",
    }

    
    def __init__(self):
        self._providers: Dict[str, BaseLLMProvider] = {}
        self._init_providers()
    
    def _is_valid_api_key(self, key: Optional[str]) -> bool:
        """Check if an API key is valid (not empty or placeholder)."""
        if not key:
            return False
        # Remove quotes and whitespace
        key = key.strip().strip('"').strip("'")
        # Skip placeholder values like "sk-..." or "..."
        if key in ("...", "sk-...", "your-api-key", "your_api_key", "placeholder"):
            return False
        if len(key) < 10:  # Real API keys are longer
            return False
        return True
    
    def _init_providers(self):
        """Initialize available providers based on API keys."""
        # Ollama (local, highest priority)
        if settings.ollama_base_url:
            try:
                self._providers["ollama"] = OllamaProvider(settings.ollama_base_url)
                logger.info("✅ Ollama provider initialized")
            except Exception as e:
                logger.error(f"❌ Failed to initialize Ollama: {e}")
        else:
            logger.debug("Ollama base URL not configured")
        
        # Google Gemini
        if self._is_valid_api_key(settings.google_api_key):
            try:
                clean_key = settings.google_api_key.strip().strip('"').strip("'")
                self._providers["google"] = GoogleProvider(clean_key)
                logger.info("✅ Google Gemini provider initialized")
            except Exception as e:
                logger.error(f"❌ Failed to initialize Google: {e}")
        else:
            logger.debug("Google API key not configured or invalid")
        
        # OpenAI
        if self._is_valid_api_key(settings.openai_api_key):
            try:
                clean_key = settings.openai_api_key.strip().strip('"').strip("'")
                self._providers["openai"] = OpenAIProvider(clean_key)
                logger.info("✅ OpenAI provider initialized")
            except Exception as e:
                logger.error(f"❌ Failed to initialize OpenAI: {e}")
        else:
            logger.debug("OpenAI API key not configured or invalid")
        
        # Moonshot / Kimi
        if self._is_valid_api_key(settings.moonshot_api_key):
            try:
                # Strip quotes from API key
                clean_key = settings.moonshot_api_key.strip().strip('"').strip("'")
                self._providers["moonshot"] = MoonshotProvider(clean_key)
                logger.info("✅ Moonshot/Kimi provider initialized")
            except Exception as e:
                logger.error(f"❌ Failed to initialize Moonshot: {e}")
        else:
            logger.debug("Moonshot API key not configured or invalid")
        
        # Anthropic
        if self._is_valid_api_key(settings.anthropic_api_key):
            try:
                clean_key = settings.anthropic_api_key.strip().strip('"').strip("'")
                self._providers["anthropic"] = AnthropicProvider(clean_key)
                logger.info("✅ Anthropic provider initialized")
            except Exception as e:
                logger.error(f"❌ Failed to initialize Anthropic: {e}")
        else:
            logger.debug("Anthropic API key not configured or invalid")
        
        if not self._providers:
            logger.warning("⚠️ No LLM providers configured! Set OLLAMA_BASE_URL, GOOGLE_API_KEY, OPENAI_API_KEY, MOONSHOT_API_KEY, or ANTHROPIC_API_KEY")
        else:
            default = get_default_provider()
            available = list(self._providers.keys())
            logger.info(f"🤖 Default LLM provider: {default} (available: {available})")

    
    def _get_provider(self, provider: Optional[str] = None) -> BaseLLMProvider:
        """Get provider instance."""
        provider = provider or get_default_provider()
        
        if provider not in self._providers:
            available = list(self._providers.keys())
            if available:
                logger.warning(f"Provider '{provider}' not available, using '{available[0]}'")
                return self._providers[available[0]]
            raise ValueError(f"No LLM providers available. Configure at least one API key.")
        
        return self._providers[provider]
    
    def _get_model(self, provider: str, model: Optional[str] = None) -> str:
        """Get model name, using default if not specified."""
        if model:
            return model
        return self.DEFAULT_MODELS.get(provider, "")
    
    async def complete(
        self,
        prompt: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        """Complete a prompt with specified provider.
        
        Args:
            prompt: The prompt to complete
            provider: Provider name (openai, moonshot, anthropic) - uses default if None
            model: Model name - uses provider default if None
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            
        Returns:
            Dict with content, token counts, and cost
        """
        # Determine provider and model
        provider_name = provider or get_default_provider()
        provider_instance = self._get_provider(provider_name)
        model_name = self._get_model(provider_name, model)
        
        logger.info(f"Using provider: {provider_name}, model: {model_name}")
        
        # Get completion
        result = await provider_instance.complete(
            prompt=prompt,
            model=model_name,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        # Calculate cost
        cost = provider_instance.calculate_cost(
            provider_name,
            model_name,
            result["input_tokens"],
            result["output_tokens"],
        )
        
        return {
            **result,
            **cost,
            "provider": provider_name,
            "model": model_name,
        }
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        """Chat completion with message history."""
        provider_name = provider or get_default_provider()
        provider_instance = self._get_provider(provider_name)
        model_name = self._get_model(provider_name, model)
        
        result = await provider_instance.chat(
            messages=messages,
            model=model_name,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        cost = provider_instance.calculate_cost(
            provider_name,
            model_name,
            result["input_tokens"],
            result["output_tokens"],
        )
        
        return {
            **result,
            **cost,
            "provider": provider_name,
            "model": model_name,
        }
    
    async def generate_embeddings(
        self,
        texts: List[str],
        provider: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate embeddings for texts.
        
        Note: Only OpenAI supports embeddings in this implementation.
        For other providers, falls back to OpenAI or raises error.
        """
        # Embeddings are typically only available from OpenAI
        if "openai" not in self._providers:
            raise ValueError("Embeddings require OpenAI provider")
        
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        
        response = await client.embeddings.create(
            model="text-embedding-3-large",
            input=texts,
        )
        
        total_tokens = response.usage.total_tokens
        cost = (total_tokens / 1_000_000) * 0.13  # $0.13 per 1M tokens
        
        return {
            "embeddings": [item.embedding for item in response.data],
            "total_tokens": total_tokens,
            "cost": round(cost, 6),
            "provider": "openai",
            "model": "text-embedding-3-large",
        }
    
    def get_available_providers(self) -> List[str]:
        """Get list of configured providers."""
        return list(self._providers.keys())
    
    def get_provider_models(self, provider: str) -> List[str]:
        """Get available models for a provider."""
        models = {
            "ollama": ["qwen3-vl:30b", "glm-4.7-flash:bf16", "llama3:70b", "qwen3-vl", "llama3:8b", "mixtral", "deepseek-r1", "gemma2"],

            "google": ["gemini-2.0-flash", "gemini-1.5-pro", "gemini-1.5-flash"],
            "openai": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo"],
            "moonshot": ["moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"],
            "anthropic": ["claude-3-5-sonnet-20241022", "claude-3-haiku-20240307"],
        }
        return models.get(provider, [])



# Singleton instance
_llm_service: Optional[LLMService] = None


def get_llm_service() -> LLMService:
    """Get LLM service singleton."""
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service
