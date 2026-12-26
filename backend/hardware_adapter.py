"""Hardware adapter boundary. No real machine protocol is implemented.

A production adapter may be added only after the cabinet controller protocol,
electrical interface, and vendor-independent command acknowledgements are verified.
"""
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class MachineResult:
    accepted: bool
    completed: bool
    command_ref: str | None = None
    message: str = ""

class HardwareAdapter(Protocol):
    def health(self, machine_id: str) -> MachineResult: ...
    def release_slot(self, machine_id: str, slot_number: int, rental_id: str) -> MachineResult: ...
    def confirm_return(self, machine_id: str, slot_number: int, rental_id: str) -> MachineResult: ...

class DisabledHardwareAdapter:
    """Safe default: every physical command is rejected."""
    def health(self, machine_id: str) -> MachineResult:
        return MachineResult(False, False, message="Hardware adapter is not configured")
    def release_slot(self, machine_id: str, slot_number: int, rental_id: str) -> MachineResult:
        return MachineResult(False, False, message="Physical release disabled; no command sent")
    def confirm_return(self, machine_id: str, slot_number: int, rental_id: str) -> MachineResult:
        return MachineResult(False, False, message="Return confirmation unavailable; no command sent")
