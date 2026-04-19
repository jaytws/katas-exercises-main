"""
PII Redaction using Microsoft Presidio.

Uses NER-based detection for context-aware PII identification.
This is more robust than regex and catches PII that pattern matching might miss.
"""

from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig


class PresidioPIIRedactor:
    """
    Context-aware PII redaction using Microsoft Presidio.

    Detects:
    - EMAIL_ADDRESS (e.g., alex.support@example.com)
    - PHONE_NUMBER (e.g., +44 7700 900123)
    """

    def __init__(self, score_threshold: float = 0.5):
        """
        Initialize analyzer and anonymizer engines.

        Args:
            score_threshold: Confidence threshold for PII detection (0.0-1.0).
                           Higher = stricter (fewer false positives).
                           Default 0.5 is balanced.
        """
        self.analyzer = AnalyzerEngine()
        self.anonymizer = AnonymizerEngine()
        self.score_threshold = score_threshold

    def redact(self, text: str) -> str:
        """
        Redact PII from text using Presidio NER.

        Args:
            text: Input text potentially containing PII

        Returns:
            Text with PII replaced by [REDACTED_<TYPE>]
        """
        if not text:
            return text

        try:
            # Step 1: Analyze - find all PII entities
            results = self.analyzer.analyze(
                text=text,
                language="en",
                entities=["EMAIL_ADDRESS", "PHONE_NUMBER"],
                score_threshold=self.score_threshold
            )

            # Step 2: Anonymize - replace PII with placeholders
            redacted = self.anonymizer.anonymize(
                text=text,
                analyzer_results=results,
                operators={
                    "EMAIL_ADDRESS": OperatorConfig("replace", {"new_value": "[REDACTED_EMAIL]"}),
                    "PHONE_NUMBER": OperatorConfig("replace", {"new_value": "[REDACTED_PHONE]"}),
                }
            )

            return redacted.text
        except Exception as e:
            # Fallback: return original text if Presidio fails
            print(f"Warning: PII redaction failed: {e}. Returning original text.")
            return text


# Singleton instance (expensive to initialize, reuse across calls)
_redactor = None


def get_pii_redactor() -> PresidioPIIRedactor:
    """Get or create the PII redactor (lazy initialization)."""
    global _redactor
    if _redactor is None:
        print("Initializing Presidio PII redactor (first run may take a few seconds)...")
        _redactor = PresidioPIIRedactor(score_threshold=0.5)
    return _redactor


def redact_pii_presidio(text: str) -> str:
    """
    Convenience function to redact PII from text using Presidio.

    Args:
        text: Input text potentially containing PII

    Returns:
        Text with PII replaced by [REDACTED_<TYPE>]
    """
    redactor = get_pii_redactor()
    return redactor.redact(text)
