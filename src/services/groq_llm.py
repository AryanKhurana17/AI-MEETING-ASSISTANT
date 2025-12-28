"""
Groq LLM Service.
Provides fast LLM inference for meeting intelligence.
"""

import asyncio
from typing import AsyncGenerator, List, Optional
from dataclasses import dataclass

from groq import AsyncGroq

from ..utils.config import config
from ..utils.logger import logger


@dataclass
class LLMResponse:
    """Response from LLM."""
    content: str
    model: str
    tokens_used: int
    finish_reason: str


class GroqLLMService:
    """
    Groq LLM service for fast inference.
    
    Features:
    - Streaming responses for low latency
    - Optimized prompts for meeting context
    - Fallback handling
    """
    
    # System prompt for meeting assistant
    SYSTEM_PROMPT = """You are an intelligent meeting assistant. Your role is to:
1. Understand and summarize meeting discussions
2. Identify key decisions and action items
3. Track topics being discussed
4. Answer questions about the meeting content

Guidelines:
- Be concise and precise
- Focus on actionable information
- Use bullet points for clarity
- Highlight important decisions with "DECISION:"
- Highlight action items with "ACTION:"
- When summarizing, organize by topic

Current meeting context will be provided. Respond based ONLY on the provided context."""

    def __init__(self):
        self.api_key = config.groq_api_key
        self.model = config.llm_model
        self.temperature = config.llm_temperature
        self.max_tokens = config.llm_max_tokens
        
        self._client: Optional[AsyncGroq] = None
    
    async def initialize(self) -> bool:
        """Initialize the Groq client."""
        try:
            self._client = AsyncGroq(api_key=self.api_key)
            logger.info(f"Initialized Groq LLM service with model: {self.model}")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize Groq client: {e}")
            return False
    
    async def generate(
        self,
        prompt: str,
        context: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> LLMResponse:
        """Generate a response from the LLM."""
        if not self._client:
            await self.initialize()
        
        messages = [
            {"role": "system", "content": system_prompt or self.SYSTEM_PROMPT}
        ]
        
        # Add context if provided
        if context:
            messages.append({
                "role": "user",
                "content": f"Meeting Context:\n{context}"
            })
            messages.append({
                "role": "assistant", 
                "content": "I've reviewed the meeting context. What would you like to know?"
            })
        
        messages.append({"role": "user", "content": prompt})
        
        try:
            response = await self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
            
            return LLMResponse(
                content=response.choices[0].message.content,
                model=response.model,
                tokens_used=response.usage.total_tokens if response.usage else 0,
                finish_reason=response.choices[0].finish_reason,
            )
            
        except Exception as e:
            logger.error(f"LLM generation error: {e}")
            return LLMResponse(
                content=f"Error generating response: {str(e)}",
                model=self.model,
                tokens_used=0,
                finish_reason="error",
            )
    
    async def generate_stream(
        self,
        prompt: str,
        context: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        """Generate a streaming response from the LLM."""
        if not self._client:
            await self.initialize()
        
        messages = [
            {"role": "system", "content": system_prompt or self.SYSTEM_PROMPT}
        ]
        
        if context:
            messages.append({
                "role": "user",
                "content": f"Meeting Context:\n{context}"
            })
            messages.append({
                "role": "assistant",
                "content": "I've reviewed the meeting context. What would you like to know?"
            })
        
        messages.append({"role": "user", "content": prompt})
        
        try:
            stream = await self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                stream=True,
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            logger.error(f"LLM streaming error: {e}")
            yield f"Error: {str(e)}"
    
    async def summarize_meeting(self, transcript: str) -> str:
        """Generate a meeting summary."""
        prompt = """Based on the meeting transcript above, provide:

1. **Summary** (2-3 sentences overview)
2. **Key Topics Discussed** (bullet points)
3. **Decisions Made** (if any)
4. **Action Items** (if any)
5. **Questions Raised** (if any unresolved)

Be concise and focus on the most important points."""
        
        response = await self.generate(prompt, context=transcript)
        return response.content
    
    async def get_current_topics(self, transcript: str) -> str:
        """Get topics currently being discussed."""
        prompt = """What topics are currently being discussed in this meeting?
List the main topics as bullet points, with the most recent/current topic first.
Keep it brief - just topic names with 1-line descriptions."""
        
        response = await self.generate(prompt, context=transcript)
        return response.content
    
    async def get_decisions(self, transcript: str) -> str:
        """Extract decisions made in the meeting."""
        prompt = """List all decisions that have been made in this meeting so far.
Format each as: "DECISION: [description] (by [who if known])"
If no clear decisions have been made, state that."""
        
        response = await self.generate(prompt, context=transcript)
        return response.content
    
    async def answer_question(self, question: str, transcript: str) -> str:
        """Answer a question about the meeting."""
        prompt = f"""Based on the meeting context, please answer this question:

{question}

If the answer cannot be determined from the meeting context, say so."""
        
        response = await self.generate(prompt, context=transcript)
        return response.content
    
    async def summarize_for_memory(self, transcript: str) -> str:
        """Create a condensed summary for memory management."""
        prompt = """Create a very condensed summary of this conversation segment.
Focus on: key points discussed, any decisions made, and important context.
Keep it to 3-5 sentences maximum. This will be used to maintain context in a long meeting."""
        
        response = await self.generate(prompt, context=transcript)
        return response.content
