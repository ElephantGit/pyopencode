import pytest
from ai_coder.permission.rules import PermissionRule, PermissionAction, PermissionEvaluator


class TestPermissionRule:
    def test_create_rule(self):
        rule = PermissionRule("read", "*.py", PermissionAction.ALLOW)
        
        assert rule.tool == "read"
        assert rule.pattern == "*.py"
        assert rule.action == PermissionAction.ALLOW
    
    def test_rule_equality(self):
        rule1 = PermissionRule("read", "*.py", PermissionAction.ALLOW)
        rule2 = PermissionRule("read", "*.py", PermissionAction.ALLOW)
        rule3 = PermissionRule("write", "*.py", PermissionAction.ALLOW)
        
        assert rule1 == rule2
        assert rule1 != rule3
        assert rule1 != "not a rule"
    
    def test_rule_repr(self):
        rule = PermissionRule("read", "*.py", PermissionAction.ALLOW)
        
        assert "read" in repr(rule)
        assert "*.py" in repr(rule)
        assert "allow" in repr(rule)


class TestPermissionEvaluator:
    def test_evaluate_allow_all(self):
        rules = [PermissionRule("*", "*", PermissionAction.ALLOW)]
        
        result = PermissionEvaluator.evaluate("read", "file.txt", rules)
        
        assert result == PermissionAction.ALLOW
    
    def test_evaluate_deny_by_default(self):
        rules = []
        
        result = PermissionEvaluator.evaluate("read", "file.txt", rules)
        
        assert result == PermissionAction.DENY
    
    def test_evaluate_specific_tool(self):
        rules = [
            PermissionRule("read", "*", PermissionAction.ALLOW),
            PermissionRule("write", "*", PermissionAction.DENY),
        ]
        
        assert PermissionEvaluator.evaluate("read", "file.txt", rules) == PermissionAction.ALLOW
        assert PermissionEvaluator.evaluate("write", "file.txt", rules) == PermissionAction.DENY
    
    def test_evaluate_pattern_matching(self):
        rules = [
            PermissionRule("read", "*.env", PermissionAction.ASK),
            PermissionRule("read", "*", PermissionAction.ALLOW),
        ]
        
        assert PermissionEvaluator.evaluate("read", "config.env", rules) == PermissionAction.ASK
        assert PermissionEvaluator.evaluate("read", "file.py", rules) == PermissionAction.ALLOW
    
    def test_evaluate_override_order(self):
        rules = [
            PermissionRule("*", "*", PermissionAction.DENY),
            PermissionRule("read", "*", PermissionAction.ALLOW),
        ]
        
        result = PermissionEvaluator.evaluate("read", "file.txt", rules)
        
        assert result == PermissionAction.ALLOW
    
    def test_evaluate_wildcard_tool(self):
        rules = [
            PermissionRule("*", "*", PermissionAction.ALLOW),
            PermissionRule("dangerous", "*", PermissionAction.DENY),
        ]
        
        assert PermissionEvaluator.evaluate("read", "file.txt", rules) == PermissionAction.ALLOW
        assert PermissionEvaluator.evaluate("dangerous", "file.txt", rules) == PermissionAction.DENY


class TestPermissionEvaluatorFromConfig:
    def test_from_config_simple(self):
        config = {"*": "allow"}
        
        rules = PermissionEvaluator.from_config(config)
        
        assert len(rules) == 1
        assert rules[0].tool == "*"
        assert rules[0].pattern == "*"
        assert rules[0].action == PermissionAction.ALLOW
    
    def test_from_config_nested(self):
        config = {
            "read": {"*.env": "ask", "*": "allow"},
            "write": {"*": "deny"},
        }
        
        rules = PermissionEvaluator.from_config(config)
        
        assert len(rules) == 3
        
        read_rules = [r for r in rules if r.tool == "read"]
        assert len(read_rules) == 2
    
    def test_from_config_empty(self):
        rules = PermissionEvaluator.from_config({})
        
        assert len(rules) == 0


class TestPermissionEvaluatorMerge:
    def test_merge_empty(self):
        result = PermissionEvaluator.merge([])
        
        assert len(result) == 0
    
    def test_merge_single(self):
        rules = [PermissionRule("read", "*", PermissionAction.ALLOW)]
        
        result = PermissionEvaluator.merge(rules)
        
        assert len(result) == 1
        assert result[0] == rules[0]
    
    def test_merge_multiple(self):
        base = [PermissionRule("read", "*", PermissionAction.ALLOW)]
        override = [PermissionRule("write", "*", PermissionAction.DENY)]
        
        result = PermissionEvaluator.merge(base, override)
        
        assert len(result) == 2
        assert result[0] == base[0]
        assert result[1] == override[0]
    
    def test_merge_preserves_order(self):
        rules1 = [PermissionRule("a", "*", PermissionAction.ALLOW)]
        rules2 = [PermissionRule("b", "*", PermissionAction.ALLOW)]
        rules3 = [PermissionRule("c", "*", PermissionAction.ALLOW)]
        
        result = PermissionEvaluator.merge(rules1, rules2, rules3)
        
        assert len(result) == 3
        assert result[0].tool == "a"
        assert result[1].tool == "b"
        assert result[2].tool == "c"


class TestPermissionEvaluatorToDict:
    def test_to_dict_simple(self):
        rules = [PermissionRule("*", "*", PermissionAction.ALLOW)]
        
        config = PermissionEvaluator.to_dict(rules)
        
        assert config == {"*": "allow"}
    
    def test_to_dict_nested(self):
        rules = [
            PermissionRule("read", "*.env", PermissionAction.ASK),
            PermissionRule("read", "*.py", PermissionAction.ALLOW),
        ]
        
        config = PermissionEvaluator.to_dict(rules)
        
        assert config["read"]["*.env"] == "ask"
        assert config["read"]["*.py"] == "allow"
    
    def test_to_dict_empty(self):
        config = PermissionEvaluator.to_dict([])
        
        assert config == {}
