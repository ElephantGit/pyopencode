from enum import Enum
from typing import Any, Dict, List
import fnmatch


class PermissionAction(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    ASK = "ask"


class PermissionRule:
    def __init__(
        self,
        tool: str,
        pattern: str,
        action: PermissionAction
    ):
        self.tool = tool
        self.pattern = pattern
        self.action = action
    
    def __repr__(self) -> str:
        return f"PermissionRule(tool='{self.tool}', pattern='{self.pattern}', action='{self.action}')"
    
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PermissionRule):
            return False
        return (
            self.tool == other.tool and
            self.pattern == other.pattern and
            self.action == other.action
        )
    
    def specificity(self) -> int:
        """模式特异性：更具体的模式返回更高值"""
        if self.pattern == "*":
            return 0
        return self.pattern.count("*") + self.pattern.count("?")


class PermissionEvaluator:
    @staticmethod
    def evaluate(
        tool: str,
        target: str,
        rules: List[PermissionRule]
    ) -> PermissionAction:
        result = PermissionAction.DENY
        best_specificity = -1
        
        for rule in rules:
            if rule.tool != "*" and rule.tool != tool:
                continue
            
            if not fnmatch.fnmatch(target, rule.pattern):
                continue
            
            rule_specificity = rule.specificity()
            if rule_specificity >= best_specificity:
                best_specificity = rule_specificity
                result = rule.action
        
        return result
    
    @staticmethod
    def from_config(config: Dict[str, Any]) -> List[PermissionRule]:
        rules: List[PermissionRule] = []
        
        for key, value in config.items():
            if isinstance(value, str):
                rules.append(PermissionRule(
                    tool=key,
                    pattern="*",
                    action=PermissionAction(value)
                ))
            elif isinstance(value, dict):
                for pattern, action in value.items():
                    rules.append(PermissionRule(
                        tool=key,
                        pattern=pattern,
                        action=PermissionAction(action)
                    ))
        
        return rules
    
    @staticmethod
    def merge(
        base: List[PermissionRule],
        *overrides: List[PermissionRule]
    ) -> List[PermissionRule]:
        result = list(base)
        for override in overrides:
            result.extend(override)
        return result
    
    @staticmethod
    def to_dict(rules: List[PermissionRule]) -> Dict[str, Any]:
        config: Dict[str, Any] = {}
        
        for rule in rules:
            if rule.pattern == "*":
                config[rule.tool] = rule.action.value
            else:
                if rule.tool not in config:
                    config[rule.tool] = {}
                if isinstance(config[rule.tool], dict):
                    config[rule.tool][rule.pattern] = rule.action.value
        
        return config
