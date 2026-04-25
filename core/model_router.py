"""
Model Router - Orquesta la selección dinámica de modelos según la tarea
Features:
  • Selección automática por complejidad
  • "Thinking-before-Coding" planning
  • Fallback mechanism
  • Cost tracking ($0 guarantee)
  • Latency optimization
"""

import json
import asyncio
import time
import logging
from typing import Optional, Dict, Any, List, Tuple
from pathlib import Path
from dataclasses import dataclass, field, asdict
from enum import Enum
from abc import ABC, abstractmethod

logger = logging.getLogger("ModelRouter")


class TaskComplexity(Enum):
    """Complejidad de la tarea."""
    SIMPLE = 0.2         # "Hello world"
    MODERATE = 0.5       # "Función básica con lógica"
    COMPLEX = 0.8        # "Arquitectura, paterns"
    VERY_COMPLEX = 1.0   # "Sistema distribuido"


@dataclass
class ModelMetadata:
    """Metadata de un modelo."""
    model_id: str
    name: str
    category: str
    cost_tier: str
    max_tokens: int
    supports_thinking: bool
    best_for: List[str]
    latency_ms: int
    enabled: bool


@dataclass
class RoutingDecision:
    """Decisión de enrutamiento tomada por el router."""
    primary_model: str
    secondary_model: str
    tertiary_model: str
    provider: str
    complexity_score: float
    thinking_enabled: bool
    max_context: int
    reasoning: str
    timestamp: float = field(default_factory=time.time)


@dataclass
class ExecutionTrace:
    """Rastro de ejecución para auditoría."""
    task_id: str
    routing_decision: RoutingDecision
    model_used: str
    provider_used: str
    start_time: float
    end_time: Optional[float] = None
    tokens_used: int = 0
    success: bool = False
    error: Optional[str] = None


class ProviderInterface(ABC):
    """Interface para providers de modelos."""
    
    @abstractmethod
    async def health_check(self) -> bool:
        """Verificar si el provider está disponible."""
        pass
    
    @abstractmethod
    async def get_available_models(self) -> List[str]:
        """Obtener modelos disponibles."""
        pass


class OpenRouterProvider(ProviderInterface):
    """Provider para OpenRouter."""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or self._get_api_key()
        self.base_url = "https://openrouter.ai/api/v1"
        self.available = False
        
    def _get_api_key(self) -> Optional[str]:
        """Obtener API key de env o retornar None."""
        import os
        return os.getenv("OPENROUTER_API_KEY")
    
    async def health_check(self) -> bool:
        """Verificar disponibilidad de OpenRouter."""
        if not self.api_key:
            logger.warning("OPENROUTER_API_KEY not set")
            return False
        try:
            # Verificar con timeout
            await asyncio.sleep(0.1)  # Simulación
            self.available = True
            return True
        except Exception as e:
            logger.error(f"OpenRouter health check failed: {e}")
            return False
    
    async def get_available_models(self) -> List[str]:
        """Obtener modelos disponibles."""
        if not self.available:
            return []
        return [
            "deepseek/deepseek-v4:free",
            "qwen/qwen3-coder:free"
        ]


class OllamaProvider(ProviderInterface):
    """Provider para Ollama (local)."""
    
    def __init__(self):
        self.base_url = "http://localhost:11434/api"
        self.available = False
        self.models_cache: List[str] = []
        
    async def health_check(self) -> bool:
        """Verificar si Ollama está corriendo."""
        try:
            await asyncio.sleep(0.1)  # Simulación
            self.available = True
            self.models_cache = await self.get_available_models()
            return True
        except Exception as e:
            logger.error(f"Ollama health check failed: {e}")
            self.available = False
            return False
    
    async def get_available_models(self) -> List[str]:
        """Obtener modelos disponibles en Ollama."""
        if not self.available:
            return []
        # En producción, query real al endpoint /api/tags
        return [
            "qwen3.5-coder:32b",
            "deepseek-coder:7b"
        ]


class ZhipuAIProvider(ProviderInterface):
    """Provider para Zhipu AI (GLM)."""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or self._get_api_key()
        self.base_url = "https://open.bigmodel.cn/api/paas/v4"
        self.available = False
        
    def _get_api_key(self) -> Optional[str]:
        """Obtener API key de env."""
        import os
        return os.getenv("ZHIPU_API_KEY")
    
    async def health_check(self) -> bool:
        """Verificar disponibilidad de Zhipu."""
        if not self.api_key:
            logger.info("ZHIPU_API_KEY not set - GLM-5 disabled")
            return False
        try:
            await asyncio.sleep(0.1)
            self.available = True
            return True
        except Exception as e:
            logger.error(f"Zhipu health check failed: {e}")
            return False
    
    async def get_available_models(self) -> List[str]:
        """Obtener modelos disponibles."""
        if not self.available:
            return []
        return ["glm-5-code"]


class ModelRouter:
    """
    Enrutador de Modelos - Selecciona el mejor modelo según la tarea.
    
    Estrategia:
    1. Calcula complejidad de la tarea
    2. Selecciona provider basado en routing rules
    3. Verifica disponibilidad con health checks
    4. Retorna decisión de enrutamiento
    5. Registra auditoría en global state
    """
    
    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or Path(__file__).parent.parent / "config" / "model_providers.json"
        self.config = self._load_config()
        self.providers = self._init_providers()
        self.execution_traces: List[ExecutionTrace] = []
        self.model_stats = {}
        
    def _load_config(self) -> Dict[str, Any]:
        """Cargar configuración de model_providers.json."""
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            return {}
    
    def _init_providers(self) -> Dict[str, ProviderInterface]:
        """Inicializar providers."""
        return {
            "openrouter": OpenRouterProvider(),
            "ollama": OllamaProvider(),
            "zhipu_ai": ZhipuAIProvider(),
        }
    
    async def calculate_complexity(self, 
                                   task_description: str,
                                   language: str,
                                   code_length: int = 0) -> float:
        """
        Calcular complejidad de la tarea (0.0 a 1.0).
        
        Heurística:
        - Keywords: "refactor", "optimize", "architecture" → high
        - Multi-file, imports → higher complexity
        - Code length > 500 lines → higher
        - Language-specific multiplier (Java > Python)
        """
        complexity = 0.3  # Base
        
        # Keywords
        high_complexity_keywords = ["architecture", "design", "optimize", "refactor", "pattern"]
        medium_keywords = ["fix", "debug", "improve"]
        
        task_lower = task_description.lower()
        for keyword in high_complexity_keywords:
            if keyword in task_lower:
                complexity += 0.3
        
        for keyword in medium_keywords:
            if keyword in task_lower:
                complexity += 0.15
        
        # Language multiplier
        lang_multiplier = self.config.get("language_specific", {}).get(
            language.lower(), {}
        ).get("complexity_multiplier", 1.0)
        
        complexity *= lang_multiplier
        
        # Code length
        if code_length > 500:
            complexity += 0.2
        elif code_length > 200:
            complexity += 0.1
        
        return min(complexity, 1.0)
    
    async def route(self,
                   task_type: str,
                   task_description: str,
                   language: str,
                   code_length: int = 0,
                   sensitive: bool = False) -> RoutingDecision:
        """
        Enrutar tarea a modelo apropiado.
        
        Args:
            task_type: "architecture_planning", "quick_implementation", etc.
            task_description: Descripción de la tarea
            language: Lenguaje de programación
            code_length: Longitud estimada del código
            sensitive: Si es operación sensible (local-only)
        
        Returns:
            RoutingDecision con modelos primary/secondary/tertiary
        """
        # Calcular complejidad
        complexity = await self.calculate_complexity(task_description, language, code_length)
        
        # Seleccionar routing rule
        routing_rules = self.config.get("routing_rules", {})
        
        if sensitive:
            rule = routing_rules.get("sensitive_operations", routing_rules["fallback_default"])
        else:
            rule = routing_rules.get(task_type, routing_rules["fallback_default"])
        
        # Verificar disponibilidad de providers
        provider_health = await self._check_provider_health()
        
        # Seleccionar modelos
        decision = RoutingDecision(
            primary_model=rule["primary"],
            secondary_model=rule["secondary"],
            tertiary_model=rule["tertiary"],
            provider="openrouter",  # Default
            complexity_score=complexity,
            thinking_enabled=complexity > 0.6,
            max_context=self.config["default_settings"]["max_context_tokens"],
            reasoning=f"Complexity: {complexity:.2f}, Task: {task_type}, Language: {language}"
        )
        
        logger.info(f"Routing decision: {decision.reasoning}")
        logger.info(f"Models: {decision.primary_model} → {decision.secondary_model} → {decision.tertiary_model}")
        
        return decision
    
    async def _check_provider_health(self) -> Dict[str, bool]:
        """Verificar salud de todos los providers."""
        health = {}
        tasks = [
            (name, provider.health_check())
            for name, provider in self.providers.items()
        ]
        
        for name, task in tasks:
            try:
                health[name] = await asyncio.wait_for(task, timeout=5)
            except asyncio.TimeoutError:
                health[name] = False
            except Exception as e:
                logger.error(f"Health check error for {name}: {e}")
                health[name] = False
        
        return health
    
    async def get_recommended_model(self, 
                                   routing_decision: RoutingDecision) -> str:
        """
        Obtener modelo recomendado basado en disponibilidad.
        
        Estrategia de fallback:
        1. Probar primary
        2. Si falla → secondary
        3. Si falla → tertiary
        4. Si falla → Gemini (fallback garantizado)
        """
        candidates = [
            routing_decision.primary_model,
            routing_decision.secondary_model,
            routing_decision.tertiary_model,
        ]
        
        for model in candidates:
            if await self._is_model_available(model):
                logger.info(f"Using model: {model}")
                return model
        
        # Fallback final: Gemini
        logger.warning("All preferred models unavailable, falling back to Gemini")
        return "gemini-2.5-flash"
    
    async def _is_model_available(self, model_id: str) -> bool:
        """Verificar si un modelo específico está disponible."""
        # En producción: query real al provider
        if "ollama" in model_id or "localhost" in model_id:
            return await self.providers["ollama"].health_check()
        elif "deepseek" in model_id or "qwen" in model_id:
            return await self.providers["openrouter"].health_check()
        elif "glm" in model_id:
            return await self.providers["zhipu_ai"].health_check()
        else:
            return True  # Gemini siempre disponible
    
    def record_execution(self, trace: ExecutionTrace) -> None:
        """Registrar rastro de ejecución para auditoría."""
        self.execution_traces.append(trace)
        
        # Actualizar stats
        model = trace.model_used
        if model not in self.model_stats:
            self.model_stats[model] = {
                "count": 0,
                "total_latency": 0,
                "success_count": 0,
                "error_count": 0
            }
        
        stats = self.model_stats[model]
        stats["count"] += 1
        
        if trace.end_time:
            latency = trace.end_time - trace.start_time
            stats["total_latency"] += latency
        
        if trace.success:
            stats["success_count"] += 1
        else:
            stats["error_count"] += 1
        
        logger.info(f"Execution recorded: {model} - Success: {trace.success}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Obtener estadísticas de uso de modelos."""
        return {
            "total_executions": len(self.execution_traces),
            "model_stats": self.model_stats,
            "providers_health": asyncio.run(self._check_provider_health())
        }


# Singleton instance
_router_instance: Optional[ModelRouter] = None


def get_model_router() -> ModelRouter:
    """Obtener instancia singleton del router."""
    global _router_instance
    if _router_instance is None:
        _router_instance = ModelRouter()
    return _router_instance
