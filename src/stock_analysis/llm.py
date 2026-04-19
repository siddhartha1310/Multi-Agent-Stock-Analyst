import os
from typing import List, Optional, Any
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, ChatMessage, AIMessage, HumanMessage
from langchain_core.outputs import ChatResult, ChatGeneration
from pydantic import Field, SecretStr
from openai import OpenAI

class ChatOpenRouter(BaseChatModel):
    """LangChain chat model for OpenRouter using the official OpenAI client."""
    
    openai_api_key: SecretStr = Field(alias="openai_api_key")
    base_url: str = "https://openrouter.ai/api/v1"
    model: str = "google/gemma-4-31b-it:free"
    
    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> ChatResult:
        client = OpenAI(
            base_url=self.base_url,
            api_key=self.openai_api_key.get_secret_value(),
            default_headers={
                "HTTP-Referer": "https://github.com/gemini-cli",
                "X-Title": "Stock Analyst CLI",
            }
        )
        
        formatted_messages = []
        for msg in messages:
            if isinstance(msg, HumanMessage):
                role = "user"
            elif isinstance(msg, AIMessage):
                role = "assistant"
            elif isinstance(msg, ChatMessage):
                role = msg.role
            else:
                role = "user"
            formatted_messages.append({"role": role, "content": msg.content})
            
        from loguru import logger
        logger.debug(f"Calling OpenRouter with model: {self.model}")
        
        try:
            response = client.chat.completions.create(
                model=self.model,
                messages=formatted_messages,
                **kwargs
            )
            
            if response is None:
                logger.error("OpenRouter returned None response object")
                raise ValueError("OpenRouter response is None")
                
            if not hasattr(response, 'choices') or response.choices is None:
                logger.error(f"OpenRouter response missing choices. Response: {response}")
                raise ValueError("OpenRouter response missing choices")
                
            if len(response.choices) == 0:
                logger.error("OpenRouter returned empty choices list")
                raise ValueError("OpenRouter returned no choices")

            content = response.choices[0].message.content
            generation = ChatGeneration(message=AIMessage(content=content))
            return ChatResult(generations=[generation])
        except Exception as e:
            logger.error(f"OpenRouter API call failed: {e}")
            raise e

    @property
    def _llm_type(self) -> str:
        return "openrouter"

def get_model(agent_type: str = "default") -> ChatOpenRouter:
    """
    Returns the configured OpenRouter model for the specific agent type.
    """
    from dotenv import load_dotenv
    load_dotenv(override=True)
    
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY not found in environment.")
        
    if agent_type == "quality_a":
        model_name = os.getenv("ANALYSIS_MODEL_A", "stepfun/step-3.5-flash")
    elif agent_type == "quality_b":
        model_name = os.getenv("ANALYSIS_MODEL_B", "google/gemma-4-31b-it:free")
    else:
        model_name = os.getenv("DEFAULT_MODEL", "google/gemma-4-31b-it:free")
        
    return ChatOpenRouter(
        openai_api_key=api_key,
        model=model_name
    )

