from __future__ import annotations
import re
from typing import Any, Optional

from dotenv import load_dotenv
from pydantic import BaseModel, field_validator, model_validator
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import LLMJudge
from pydantic_ai import Agent, AgentRunResult

load_dotenv()
# init_telemetry(project_name="commit-message-generator") # Fixme: initialized when executing cli 'kata run commit-message-generator'

SYSTEM_PROMPT = """You are an expert at analyzing code diffs and generating clear, informative commit messages following the conventional commit format.

Analyze the provided code diff and generate a commit message in the format:
<type>[optional scope]: <description>

Commit types and their meanings:
- feat: A new feature
- fix: A bug fix
- docs: Documentation only changes
- style: Changes that do not affect meaning (white-space, formatting, etc)
- refactor: A code change that neither fixes a bug nor adds a feature
- perf: A code change that improves performance
- test: Adding missing tests or correcting existing tests
- build: Changes that affect the build system or external dependencies
- ci: Changes to CI configuration files and scripts
- chore: Other changes that don't modify src or test files

Guidelines for your response:
- Use present tense ("add feature" not "added feature")
- Keep subject line under 50 characters
- Capitalize the first letter of the description
- Don't end the subject line with a period
- Be specific about what changed
- Include scope only when relevant (e.g., auth, database, models)
- For refactors and improvements, mention the key benefit or change
- Do not include optional body or footer unless absolutely necessary

Return ONLY the commit message in the format "<type>[optional scope]: <description>" with no additional text or explanation."""


class CommitMessage(BaseModel):
    type: str
    scope: Optional[str] = ""
    description: str

    def __str__(self):
        scope_str = f"({self.scope})" if self.scope else ""
        return f"{self.type}{scope_str}: {self.description}"

    @field_validator("type")
    @classmethod
    def validate_type(cls, v):
        if v not in ["feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore"]:
            raise ValueError(f"Invalid type: {v}")
        return v

    @field_validator('description')
    @classmethod
    def validate_description(cls, v: str) -> str:
        if len(v) == 0:
            raise ValueError("Description cannot be empty")
        if len(v) > 50:
            raise ValueError(f"Description too long: {len(v)} chars (max 50)")
        return v

    @model_validator(mode='after')
    def validate_format(self):
        pattern = r'^[a-z]+(\([^)]+\))?: .+'
        formatted = str(self)
        if not re.match(pattern, formatted):
            raise ValueError(f"Message doesn't match conventional commit format: {formatted}")
        return self


class CommitMessageResult(BaseModel):
    success: bool
    message: Optional[str] = None
    error: Optional[str] = None


def main(code_diff: str) -> CommitMessageResult:
    """
    Commit Message Generator Agent

    This function should analyze a code diff and generate a clear, informative
    commit message following conventional commit format.

    Conventional Commit Format:
    <type>[optional scope]: <description>

    [optional body]

    [optional footer(s)]

    Types:
    - feat: A new feature
    - fix: A bug fix
    - docs: Documentation only changes
    - style: Changes that do not affect meaning (white-space, formatting, etc)
    - refactor: A code change that neither fixes a bug nor adds a feature
    - perf: A code change that improves performance
    - test: Adding missing tests or correcting existing tests
    - build: Changes that affect the build system or external dependencies
    - ci: Changes to CI configuration files and scripts
    - chore: Other changes that don't modify src or test files

    Guidelines:
    - Use present tense ("add feature" not "added feature")
    - Keep subject line under 50 characters
    - Capitalize subject line
    - Don't end subject line with period
    - Use body to explain what and why, not how
    - Separate subject from body with blank line
    - Include breaking change info in footer if applicable

    Args:
        code_diff: Git diff showing the changes made

    Returns:
        Well-formatted conventional commit message
    """
    agent = Agent(
        'claude-haiku-4-5-20251001',
        system_prompt=SYSTEM_PROMPT,
        output_type=CommitMessage,
    )

    try:
        result: AgentRunResult[CommitMessage] = agent.run_sync(code_diff)
        return CommitMessageResult(success=True, message=str(result.output), error=None)
    except Exception as e:
        return CommitMessageResult(success=False, message=str(e), error=str(e))

commit_message_dataset = Dataset[str, str, Any](
    cases=[
        Case(
            name="feature_addition",
            inputs="+ def reset_password(self, email: str, new_password: str) -> bool:\n+     user = self.db.get_user_by_email(email)\n+     if not user:\n+         return False\n+     user.password = hash_password(new_password)\n+     self.db.save(user)\n+     return True",
            expected_output="feat(auth): Add password reset functionality",
            metadata={"type": "feature", "scope": "auth"},
            evaluators=(
                LLMJudge(
                    model='claude-haiku-4-5-20251001',
                    rubric="Commit message should identify this as a feature addition with appropriate type and scope",
                ),
            ),
        ),
        Case(
            name="bug_fix",
            inputs="-    return price * (discount_percent / 100)\n+    return price * (1 - discount_percent / 100)",
            expected_output="fix: Correct discount calculation formula",
            metadata={"type": "bugfix", "issue": "calculation_error"},
            evaluators=(
                LLMJudge(
                    model='claude-haiku-4-5-20251001',
                    rubric="Commit message should identify this as a bug fix and briefly describe the fix",
                ),
            ),
        ),
        Case(
            name="refactoring",
            inputs='-    def get_full_name(self):\n-        return f"{self.first_name} {self.last_name}"\n+    @property\n+    def full_name(self) -> str:\n+        return f"{self.first_name} {self.last_name}"',
            expected_output="refactor(models): Simplify user name handling with properties",
            metadata={"type": "refactor", "scope": "models"},
            evaluators=(
                LLMJudge(
                    model='claude-haiku-4-5-20251001',
                    rubric="Commit message should identify this as refactoring and mention the simplification",
                ),
            ),
        ),
        Case(
            name="documentation",
            inputs="+ ### Authentication\n+ The API uses JWT tokens for authentication:\n+ ```python\n+ headers = {'Authorization': f'Bearer {token}'}\n+ ```",
            expected_output="docs: Add authentication usage examples to README",
            metadata={"type": "documentation"},
            evaluators=(
                LLMJudge(
                    model='claude-haiku-4-5-20251001',
                    rubric="Commit message should identify this as documentation and mention what was added",
                ),
            ),
        ),
        Case(
            name="performance_improvement",
            inputs='-        for user_id in user_ids:\n-            user = self.db.query("SELECT * FROM users WHERE id = ?", user_id)\n-            posts = self.db.query("SELECT * FROM posts WHERE user_id = ?", user_id)\n+        return self.db.query("SELECT u.*, p.* FROM users u LEFT JOIN posts p ON u.id = p.user_id WHERE u.id IN (?)", user_ids)',
            expected_output="perf(database): Replace N+1 queries with single JOIN query",
            metadata={"type": "performance", "improvement": "query_optimization"},
            evaluators=(
                LLMJudge(
                    model='claude-haiku-4-5-20251001',
                    rubric="Commit message should identify this as performance improvement and mention query optimization",
                ),
            ),
        ),
    ],
    evaluators=[
        LLMJudge(
            model='claude-haiku-4-5-20251001',
            rubric="Commit message should follow conventional commit format with appropriate type and clear description",
        ),
    ],
)


if __name__ == "__main__":
    report = commit_message_dataset.evaluate_sync(main)
    report.print(include_output=True,include_expected_output=True)
