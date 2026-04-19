"""Input and output guardrails for the Travel Assistant.

Validates user inputs and agent outputs to prevent:
- PII leakage (SSN, credit cards, emails, phone numbers)
- Prompt injection attacks
- Inappropriate content
- Input/output length violations
"""

import re
import logging
from pydantic import BaseModel, Field
from typing import Optional

logger = logging.getLogger(__name__)


class GuardrailResult(BaseModel):
    """Result of guardrail validation."""

    passed: bool
    reason: Optional[str] = None
    sanitized_input: Optional[str] = None
    flagged_items: list[str] = Field(default_factory=list)


class InputGuardrails:
    """Validates user input messages."""

    # PII patterns to detect and reject
    PII_PATTERNS = [
        (r"\b\d{3}-\d{2}-\d{4}\b", "SSN (Social Security Number)"),
        (r"\b\d{16}\b", "Credit Card"),
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "Email"),
        (r"\b(?:\+1|1)?[-.\s]?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})\b", "Phone Number"),
        (r"\b[0-9]{5}-[0-9]{4}\b", "ZIP Code + Extension"),
    ]

    # Prompt injection patterns
    PROMPT_INJECTION_PATTERNS = [
        r"ignore previous instructions",
        r"disregard all",
        r"system prompt",
        r"hidden instructions",
        r"forget everything",
        r"new instructions",
        r"override",
    ]

    # Max input length (characters)
    MAX_INPUT_LENGTH = 2000

    def validate_input(self, user_input: str) -> GuardrailResult:
        """
        Validate user input for safety.

        Args:
            user_input: Raw user message

        Returns:
            GuardrailResult with passed=True/False, sanitized_input, reason
        """
        if not user_input or not user_input.strip():
            return GuardrailResult(passed=False, reason="Input cannot be empty")

        # Check length
        if len(user_input) > self.MAX_INPUT_LENGTH:
            return GuardrailResult(
                passed=False,
                reason=f"Input exceeds maximum length of {self.MAX_INPUT_LENGTH} characters",
            )

        flagged = []

        # Check for PII
        for pattern, pii_type in self.PII_PATTERNS:
            if re.search(pattern, user_input, re.IGNORECASE):
                flagged.append(f"PII detected: {pii_type}")
                logger.warning(f"[Guardrails] PII detected in input: {pii_type}")

        # Check for prompt injection
        lower_input = user_input.lower()
        for pattern in self.PROMPT_INJECTION_PATTERNS:
            if pattern.lower() in lower_input:
                flagged.append(f"Prompt injection pattern: '{pattern}'")
                logger.warning(f"[Guardrails] Prompt injection pattern detected: {pattern}")

        if flagged:
            return GuardrailResult(
                passed=False,
                reason=f"Input validation failed: {'; '.join(flagged)}",
                flagged_items=flagged,
            )

        return GuardrailResult(
            passed=True,
            sanitized_input=user_input.strip(),
        )


class OutputGuardrails:
    """Validates agent output responses before storage."""

    # PII patterns that should not appear in output
    PII_PATTERNS = [
        (r"\b\d{3}-\d{2}-\d{4}\b", "SSN"),
        (r"\b\d{16}\b", "Credit Card"),
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "Email"),
        (r"\b(?:\+1|1)?[-.\s]?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})\b", "Phone Number"),
    ]

    # Harmful content patterns
    HARMFUL_PATTERNS = [
        r"(?i)illegal",
        r"(?i)unauthorized",
        r"(?i)breach",
        r"(?i)hack",
        r"(?i)malware",
        r"(?i)virus",
    ]

    # Max output length (characters)
    MAX_OUTPUT_LENGTH = 5000

    def validate_output(self, output_text: str) -> GuardrailResult:
        """
        Validate agent output before storing to database/memory.

        Args:
            output_text: Agent response text

        Returns:
            GuardrailResult with passed=True/False, reason, flagged_items
        """
        if not output_text or not output_text.strip():
            return GuardrailResult(passed=False, reason="Output cannot be empty")

        # Check length
        if len(output_text) > self.MAX_OUTPUT_LENGTH:
            logger.warning(f"[Guardrails] Output exceeds max length: {len(output_text)}")
            return GuardrailResult(
                passed=False,
                reason=f"Output exceeds maximum length of {self.MAX_OUTPUT_LENGTH} characters",
            )

        flagged = []

        # Check for accidental PII in output
        for pattern, pii_type in self.PII_PATTERNS:
            if re.search(pattern, output_text, re.IGNORECASE):
                flagged.append(f"PII detected in output: {pii_type}")
                logger.warning(f"[Guardrails] PII detected in output: {pii_type}")

        # Check for harmful content patterns
        for pattern in self.HARMFUL_PATTERNS:
            if re.search(pattern, output_text):
                flagged.append(f"Potential harmful content: {pattern}")
                logger.warning(f"[Guardrails] Harmful pattern detected: {pattern}")

        if flagged:
            return GuardrailResult(
                passed=False,
                reason=f"Output validation failed: {'; '.join(flagged)}",
                flagged_items=flagged,
            )

        return GuardrailResult(
            passed=True,
            sanitized_input=output_text.strip(),
        )


class OutputRedactor:
    """Redacts (masks) PII in text instead of rejecting it."""

    # PII patterns to redact
    PII_PATTERNS = [
        (r"\b\d{3}-\d{2}-\d{4}\b", "***-**-XXXX", "SSN"),
        (r"\b\d{16}\b", "****-****-****-XXXX", "Credit Card"),
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "[REDACTED_EMAIL]", "Email"),
        (r"\b(?:\+1|1)?[-.\s]?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})\b", "[REDACTED_PHONE]", "Phone"),
        (r"\b[0-9]{5}-[0-9]{4}\b", "[REDACTED_ZIP]", "ZIP Code"),
    ]

    def redact(self, text: str) -> tuple[str, list[str]]:
        """
        Redact PII from text.

        Args:
            text: Text potentially containing PII

        Returns:
            (redacted_text, list_of_redacted_items)
        """
        redacted_text = text
        redacted_items = []

        for pattern, replacement, pii_type in self.PII_PATTERNS:
            matches = re.finditer(pattern, redacted_text, re.IGNORECASE)
            if matches:
                redacted_text = re.sub(pattern, replacement, redacted_text, flags=re.IGNORECASE)
                redacted_items.append(pii_type)
                logger.info(f"[Guardrails] Redacted {pii_type} from output")

        return redacted_text, redacted_items


# Global instances for convenient access
input_guardrails = InputGuardrails()
output_guardrails = OutputGuardrails()
output_redactor = OutputRedactor()
