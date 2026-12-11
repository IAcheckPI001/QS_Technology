

from collections.abc import Callable

from app.util.token_counter import count_tokens
from app.modules.chatbot.schemas.system import RunContext
from app.modules.chatbot.stages.errors import ContextBudgetError, ContextConfigurationError

TRUNCATED_MARK = " …[đã rút gọn]"


class Prune:
    name = "prune"

    def __init__(
        self,
        token_budget: int,
        # (context, model) -> số token; model quyết định bảng mã tiktoken.
        token_counter: Callable[[RunContext, str], int] | None = None,
    ) -> None:
        if token_budget <= 0:
            raise ContextConfigurationError("context token budget must be positive")
        self._token_budget = token_budget
        self._token_counter = token_counter or self.estimate_context_tokens
    
    def estimate_context_tokens(self, context: RunContext, model: str) -> int:
        text = context.query.origin
        if context.conversation.summary:
            text += context.conversation.summary
        text += "".join(message.content for message in context.conversation.history)
        
        return count_tokens(text, model)

    def execute(self, context: RunContext, model: str) -> RunContext:
        if self._token_counter(context, model) <= self._token_budget:
            return context
        history = list(context.conversation.history)
        while self._token_counter(context, model) > self._token_budget and len(history) > 2:
            first_id = history[0].message_id.rsplit(":", 1)[0]
            
            remove_count = 1

            if len(history) > 1 and history[1].message_id.startswith(f"{first_id}:"):
                remove_count = 2

            if len(history) - remove_count < 2:
                break
            
            history = history[remove_count:]
            
            context = context.model_copy(update={
                "conversation": context.conversation.model_copy(update={"history": history}),
            })
        if self._token_counter(context, model) > self._token_budget:
            # Lượt cuối quá dài (vd bảng dữ liệu CRM): rút gọn nội dung thay vì báo lỗi, nếu không phiên
            # sẽ kẹt mãi vì lượt lỗi không được ghi và lượt dài vẫn là lượt cuối.
            context = self._truncate_history(context, model)
        if self._token_counter(context, model) > self._token_budget:
            # Chỉ còn câu hỏi hiện tại mà vẫn vượt: budget cấu hình quá nhỏ so với câu hỏi.
            raise ContextBudgetError("mandatory context exceeds token budget")
        return context

    def _with_history(self, context: RunContext, history: list) -> RunContext:
        return context.model_copy(update={
            "conversation": context.conversation.model_copy(update={"history": history}),
        })

    def _truncate_history(self, context: RunContext, model: str) -> RunContext:
        """Rút gọn từng tin nhắn còn lại (câu trả lời trước, câu hỏi sau) cho vừa budget; giữ phần đầu."""
        history = list(context.conversation.history)
        order = sorted(range(len(history)), key=lambda i: history[i].role != "assistant")
        for index in order:
            message = history[index]
            if not message.content:
                continue
            empty = self._with_history(context, [*history[:index], message.model_copy(update={"content": ""}), *history[index + 1:]])
            if self._token_counter(empty, model) > self._token_budget:
                history[index] = message.model_copy(update={"content": ""})
                context = empty
                continue
            # Tìm độ dài lớn nhất (theo ký tự) còn vừa budget.
            low, high = 0, len(message.content)
            while low < high:
                mid = (low + high + 1) // 2
                trial = message.model_copy(update={"content": message.content[:mid] + TRUNCATED_MARK})
                candidate = self._with_history(context, [*history[:index], trial, *history[index + 1:]])
                if self._token_counter(candidate, model) <= self._token_budget:
                    low = mid
                else:
                    high = mid - 1
            history[index] = message.model_copy(update={"content": message.content[:low] + TRUNCATED_MARK if low else ""})
            return self._with_history(context, history)
        # Đã xoá hết nội dung mà vẫn vượt: bỏ lịch sử, chỉ giữ câu hỏi hiện tại.
        return self._with_history(context, [])
