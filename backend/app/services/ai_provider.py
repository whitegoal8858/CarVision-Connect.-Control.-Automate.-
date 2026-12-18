from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from pydantic import BaseModel


class AIProviderResponse(BaseModel):
    raw_text: str
    intent: str
    confidence: float
    execution_type: str  # "direct_answer", "direct_action", "task_plan"
    priority: int = 3  # 1: CRITICAL, 2: HIGH, 3: NORMAL, 4: LOW
    scheduling_decision: str = "EXECUTE_IMMEDIATELY"  # "EXECUTE_IMMEDIATELY", "PREEMPT_CURRENT", "ENQUEUE_PRIORITY", "ENQUEUE_FIFO", "WAIT_DEPENDENCY"
    scheduling_reason: Optional[str] = None
    depends_on_intent: Optional[str] = None
    direct_action_tool: Optional[str] = None
    direct_action_params: Optional[Dict[str, Any]] = None
    planned_steps: Optional[List[Dict[str, Any]]] = None
    spoken_summary: str


class AIProvider(ABC):
    @abstractmethod
    async def process_user_query(
        self,
        query: str,
        conversation_context: List[Dict[str, str]],
        available_tools: List[Dict[str, Any]],
        language: str = "en"
    ) -> AIProviderResponse:
        """Processes user input natural language and generates an intent or tool execution plan."""
        pass
