"""One text completion per upstream SSE response; optional metadata is self-reported."""
from rehearsal.evidence_json import strict_loads


class VllmStream:
    def __init__(self, model):
        self.model = model
        self.completion_id = None
        self.finish_reason = None
        self.usage = None
        self.done = False

    def consume(self, event):
        if self.done:
            raise ValueError("Upstream emitted data after completion.")
        if event == "[DONE]":
            if self.finish_reason is None:
                raise ValueError("Upstream completed without a supported finish reason.")
            self.done = True
            return True, None
        try:
            message = strict_loads(event)
        except ValueError:
            raise ValueError("Invalid upstream event JSON.") from None
        if not isinstance(message, dict) or "error" in message:
            raise ValueError("Upstream generation failed or returned an invalid event.")
        completion_id = self.completion_id
        if "id" in message:
            value = message["id"]
            if (not isinstance(value, str) or not 1 <= len(value) <= 200
                    or completion_id is not None and value != completion_id):
                raise ValueError("Upstream completion identity changed or was invalid.")
            completion_id = value
        if "model" in message and message["model"] != self.model:
            raise ValueError("Upstream reported an unexpected model.")
        choices = message.get("choices")
        if not isinstance(choices, list) or len(choices) > 1:
            raise ValueError("Expected one upstream completion choice.")
        content, finish = None, self.finish_reason
        if choices:
            if finish is not None:
                raise ValueError("Upstream emitted a choice after its finish signal.")
            choice = choices[0]
            if (not isinstance(choice, dict) or type(choice.get("index")) is not int or choice["index"] != 0
                    or not isinstance(choice.get("delta"), dict)):
                raise ValueError("Invalid upstream completion choice.")
            content = choice["delta"].get("content")
            if content is not None:
                if not isinstance(content, str):
                    raise ValueError("Unexpected upstream content.")
                content.encode("utf-8")
            reason = choice.get("finish_reason")
            if reason is not None:
                if not isinstance(reason, str) or reason not in {"stop", "length"}:
                    raise ValueError("Unsupported upstream finish reason.")
                finish = reason
        usage = self.usage
        if "usage" in message and message["usage"] is not None:
            value = message["usage"]
            keys = ("prompt_tokens", "completion_tokens", "total_tokens")
            if usage is not None or not isinstance(value, dict):
                raise ValueError("Repeated or invalid aggregate upstream usage.")
            if any(type(value.get(key)) is not int or value[key] < 0 for key in keys):
                raise ValueError("Invalid upstream usage.")
            if value["total_tokens"] != value["prompt_tokens"] + value["completion_tokens"]:
                raise ValueError("Inconsistent upstream usage.")
            usage = {key: value[key] for key in keys}
        # Validate the whole frame before exposing its text or changing retained metadata.
        self.completion_id, self.finish_reason, self.usage = completion_id, finish, usage
        return False, content

    def commit(self, request):
        if not self.done or self.finish_reason not in {"stop", "length"}:
            raise ValueError("Upstream metadata is incomplete.")
        request._usage = dict(self.usage) if self.usage is not None else None
        request._finish_reason = self.finish_reason
