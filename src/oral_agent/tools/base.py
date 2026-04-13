from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from typing import Callable, TypeVar

from oral_agent.state import ToolExecutionResult

T = TypeVar("T", bound=dict)


class ToolExecutionError(RuntimeError):
    """Raised when a tool fails before returning a structured result."""


def build_tool_result(
    *,
    tool_name: str,
    tool_version: str,
    status: str,
    result: dict | None = None,
    raw_response: str = "",
    error_code: str = "",
    error_message: str = "",
    latency_ms: int = 0,
) -> ToolExecutionResult:
    return {
        "tool_name": tool_name,
        "tool_version": tool_version,
        "status": status,
        "result": result or {},
        "raw_response": raw_response,
        "error_code": error_code,
        "error_message": error_message,
        "latency_ms": latency_ms,
    }


def execute_tool_call(
    *,
    tool_name: str,
    tool_version: str,
    timeout_seconds: int,
    operation: Callable[[], T],
) -> tuple[T | None, ToolExecutionResult]:
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(operation)
        try:
            result = future.result(timeout=timeout_seconds)
            latency_ms = int((time.perf_counter() - start) * 1000)
            return result, build_tool_result(
                tool_name=tool_name,
                tool_version=tool_version,
                status=result.get("status", "ok"),
                result=result,
                raw_response=result.get("raw_response", ""),
                error_code=result.get("error_code", ""),
                error_message=result.get("error_message", ""),
                latency_ms=latency_ms,
            )
        except FutureTimeoutError:
            future.cancel()
            latency_ms = int((time.perf_counter() - start) * 1000)
            return None, build_tool_result(
                tool_name=tool_name,
                tool_version=tool_version,
                status="error",
                error_code="timeout",
                error_message="工具调用超时，已自动降级。",
                latency_ms=latency_ms,
            )
        except Exception as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            return None, build_tool_result(
                tool_name=tool_name,
                tool_version=tool_version,
                status="error",
                error_code="execution_failed",
                error_message=str(exc),
                latency_ms=latency_ms,
            )
