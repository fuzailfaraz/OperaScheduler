from dataclasses import dataclass, field
from enum import Enum
import copy


class ProcessState(Enum):
    WAITING = "waiting"
    READY = "ready"
    RUNNING = "running"
    FINISHED = "finished"


@dataclass
class Process:
    pid: str
    arrival: int
    burst: int
    priority: int
    remaining: int = field(init=False)
    state: ProcessState = field(default=ProcessState.WAITING)
    completion_time: int = field(default=0)
    first_run_time: int = field(default=-1)

    def __post_init__(self):
        self.remaining = self.burst

    @property
    def turnaround(self) -> int:
        return self.completion_time - self.arrival

    @property
    def waiting(self) -> int:
        return self.turnaround - self.burst

    @property
    def response(self) -> int:
        if self.first_run_time < 0:
            return -1
        return self.first_run_time - self.arrival

    def __copy__(self):
        cls = self.__class__
        result = cls.__new__(cls)
        result.__dict__.update(self.__dict__)
        return result

    def __deepcopy__(self, memo):
        cls = self.__class__
        result = cls.__new__(cls)
        memo[id(self)] = result
        for k, v in self.__dict__.items():
            setattr(result, k, copy.deepcopy(v, memo))
        return result
