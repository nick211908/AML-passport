"""
Schema definitions for AML rule flags.
"""
from typing import Literal
from pydantic import BaseModel, Field

class RuleFlag(BaseModel):
    """Schema for AML rule flags."""
    rule_id: str = Field(description="Unique identifier for the rule")
    severity: Literal["INFO", "WARN", "CRITICAL"] = Field(description="Severity level of the flag")
    description: str = Field(description="Human-readable description of why the flag was triggered")
