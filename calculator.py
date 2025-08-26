import ast
import operator as op

# Safe eval for basic math
OPS = {
    ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
    ast.USub: op.neg, ast.Pow: op.pow, ast.Mod: op.mod,
}

def _eval(node):
    if isinstance(node, ast.Num):            # numbers
        return node.n
    if isinstance(node, ast.UnaryOp):        # -n
        return OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.BinOp):          # a + b
        return OPS[type(node.op)](_eval(node.left), _eval(node.right))
    raise ValueError("Unsupported")

def safe_eval(expr: str):
    try:
        node = ast.parse(expr, mode="eval").body
        return True, _eval(node)
    except Exception:
        return False, None
