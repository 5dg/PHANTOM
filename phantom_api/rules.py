from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

MAX_RULES = 20
MAX_CONDITIONS_PER_GROUP = 10
MAX_VALUES_PER_CONDITION = 20
MAX_VALUES_PER_RULE_SET = 500

EventField = Literal[
    "event.category",
    "host.os",
    "process.name",
    "process.command_line",
    "process.parent.name",
    "script.text",
    "user.name",
]
TechniqueId = Annotated[str, Field(pattern=r"^T[0-9]{4}(\.[0-9]{3})?$")]

COMPARISONS = {
    "equals": str.__eq__,
    "contains": str.__contains__,
    "starts_with": str.startswith,
    "ends_with": str.endswith,
}


class Condition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: EventField
    op: Literal["equals", "contains", "starts_with", "ends_with"]
    values: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(
        min_length=1, max_length=MAX_VALUES_PER_CONDITION
    )

    def matches(self, fields: dict[str, str]) -> bool:
        actual = fields.get(self.field)
        if actual is None:
            return False
        compare = COMPARISONS[self.op]
        return any(compare(actual.casefold(), value.casefold()) for value in self.values)


ConditionGroup = Annotated[list[Condition], Field(max_length=MAX_CONDITIONS_PER_GROUP)]


class Match(BaseModel):
    model_config = ConfigDict(extra="forbid")

    all: ConditionGroup = []
    any: ConditionGroup = []
    none: ConditionGroup = []

    @model_validator(mode="after")
    def require_a_positive_condition(self) -> "Match":
        if not self.all and not self.any:
            raise ValueError("a rule needs at least one condition in 'all' or 'any'")
        return self


class DetectionRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
    title: str = Field(default="", max_length=120)
    technique_id: TechniqueId
    match: Match

    def covers(self, technique_id: str) -> bool:
        return technique_id == self.technique_id or technique_id.startswith(f"{self.technique_id}.")

    def matches(self, fields: dict[str, str]) -> bool:
        return (
            all(condition.matches(fields) for condition in self.match.all)
            and (not self.match.any or any(condition.matches(fields) for condition in self.match.any))
            and not any(condition.matches(fields) for condition in self.match.none)
        )


def check_rule_set(rules: list[DetectionRule]) -> list[DetectionRule]:
    if len({rule.id for rule in rules}) != len(rules):
        raise ValueError("rule ids must be unique")
    value_count = sum(
        len(condition.values)
        for rule in rules
        for condition in (*rule.match.all, *rule.match.any, *rule.match.none)
    )
    if value_count > MAX_VALUES_PER_RULE_SET:
        raise ValueError(f"a rule set may hold at most {MAX_VALUES_PER_RULE_SET} values")
    return rules


RuleSet = Annotated[
    list[DetectionRule], Field(min_length=1, max_length=MAX_RULES), AfterValidator(check_rule_set)
]

BASELINE_RULES = [
    DetectionRule.model_validate(rule)
    for rule in [
        {
            "id": "PHANTOM-T1057",
            "title": "Process listing outside the monitoring agent",
            "technique_id": "T1057",
            "match": {
                "any": [
                    {"field": "process.name", "op": "equals", "values": ["tasklist.exe"]},
                    {
                        "field": "process.command_line",
                        "op": "contains",
                        "values": ["get-process", "wmic.exe process"],
                    },
                ],
                "none": [
                    {"field": "process.parent.name", "op": "equals", "values": ["monitoring-agent.exe"]}
                ],
            },
        },
        {
            "id": "PHANTOM-T1059-001",
            "title": "PowerShell with an encoded command or bypassed execution policy",
            "technique_id": "T1059.001",
            "match": {
                "all": [
                    {"field": "process.name", "op": "equals", "values": ["powershell.exe", "pwsh.exe"]},
                    {
                        "field": "process.command_line",
                        "op": "contains",
                        "values": [" -encodedcommand ", " -enc ", " -executionpolicy bypass "],
                    },
                ]
            },
        },
        {
            "id": "PHANTOM-T1082",
            "title": "Host details collected with built-in tools",
            "technique_id": "T1082",
            "match": {
                "any": [
                    {"field": "process.name", "op": "equals", "values": ["systeminfo.exe"]},
                    {
                        "field": "process.command_line",
                        "op": "contains",
                        "values": ["wmic.exe os", "get-computerinfo", "uname -a"],
                    },
                ]
            },
        },
        {
            "id": "PHANTOM-T1016",
            "title": "Network settings read with Windows command-line tools",
            "technique_id": "T1016",
            "match": {
                "any": [
                    {
                        "field": "process.command_line",
                        "op": "starts_with",
                        "values": ["ipconfig.exe /all", "route.exe print", "arp.exe -a"],
                    }
                ],
                "none": [{"field": "process.parent.name", "op": "equals", "values": ["vpn-client.exe"]}],
            },
        },
        {
            "id": "PHANTOM-T1007",
            "title": "Services listed with sc or PowerShell",
            "technique_id": "T1007",
            "match": {
                "any": [
                    {
                        "field": "process.command_line",
                        "op": "contains",
                        "values": ["sc.exe query", "get-service"],
                    }
                ]
            },
        },
    ]
]
