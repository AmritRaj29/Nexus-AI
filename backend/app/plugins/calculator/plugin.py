import ast
import operator

_ALLOWED = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}

import math

def _evaluate(node):
    value = _step(node)
    if type(value) not in (int,float) or abs(value)>1e100 or not math.isfinite(value):
        raise ValueError("Result outside supported range.")
    return value

def _step(node):
    if isinstance(node, ast.Expression):
        return _evaluate(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED:
        if isinstance(node.op, ast.Pow) and abs(_evaluate(node.right)) > 8:
            raise ValueError("Exponent is too large.")
        return _ALLOWED[type(node.op)](_evaluate(node.left), _evaluate(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED:
        return _ALLOWED[type(node.op)](_evaluate(node.operand))
    raise ValueError("Only basic arithmetic is supported.")

class CalculatorPlugin:
    def run(self, payload: dict) -> dict:
        expression = str(payload.get("expression", "")).strip()
        if not expression or len(expression) > 120:
            raise ValueError("Enter an expression (maximum 120 characters).")
        tree = ast.parse(expression, mode="eval")
        result = _evaluate(tree)
        return {"expression": expression, "result": result}
