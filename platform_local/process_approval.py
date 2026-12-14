"""Optional instance-owned approval: saved candidate state never implies ownership."""
import os
from uuid import uuid4


class ProcessApprovalError(ValueError):
    pass


class ProcessApproval:
    def __init__(self, enabled):
        self.enabled = enabled
        self.creator_pid = os.getpid()
        self.session = uuid4().hex if enabled else None

    def assert_process(self):
        if self.enabled and os.getpid() != self.creator_pid:
            raise ProcessApprovalError("gateway_process_rebuild_required")

    def owns(self, approval):
        if not self.enabled:
            return True
        return (os.getpid() == self.creator_pid and isinstance(approval, dict)
                and approval.get("gateway_session") == self.session)

    def assert_approval(self, approval):
        self.assert_process()
        if not self.owns(approval):
            raise ProcessApprovalError("candidate_requires_current_gateway_validation")

    def stamp(self, detail):
        self.assert_process()
        result = dict(detail)
        if self.enabled:
            result["gateway_session"] = self.session
        return result
