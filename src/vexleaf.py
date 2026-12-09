import re
import sys


class Token:
    def __init__(self, token_type, lexeme, val=None, errors=None):
        self.__type = token_type
        self.__raw_input = lexeme
        self.__value = val
        self.__errors = errors

    @property
    def type(self):
        return self.__type

    @property
    def raw_input(self):
        return self.__raw_input

    @property
    def val(self):
        return self.__value

    @val.setter
    def val(self, new_val):
        self.__value = new_val

    @property
    def errors(self):
        return self.__errors

    def __str__(self):
        return str(self.val)
call_elegible={}

def DFA(buffer, line_num=0, next_char=""):
    """Classify one complete lexeme (with limited support for old DFA callers)."""
    keywords = {
        "int", "boolean", "bool", "if", "else", "return", "while", "print",
        "for", "string", "class", "import", "float", "list", "Block", "array",
        "inherits", "break", "continue",
    }
    operators = {
        ">=", ">", "=", "==", "<", "<=", "!", "!=", "+", "-", "*", "%", "/",
        "**", "++", "--", ".", "+=", "-=", "*=", "/=", ";", "{", "}",
        ",", "(", ")", "[", "]",
    }

    # Compatibility with older callers that provide an operator prefix and
    # its following character separately.
    if buffer in {"<", ">", "=", "+", "-", "*", "/", "!"}:
        combined = buffer + next_char
        if combined in operators and len(combined) > len(buffer):
            return Token(combined, combined, None, line_num)

    if re.fullmatch(r'"(?:\\.|[^"\\])*"', buffer):
        value = buffer[1:-1].replace(r'\"', '"').replace(r"\\", "\\")
        return Token("STRING", buffer, value, line_num)
    if buffer.startswith('"'):
        return None
    if buffer in operators:
        return Token(buffer, buffer, None, line_num)
    if re.fullmatch(r"\d+\.\d+", buffer):
        return Token("FLOAT", buffer, float(buffer), line_num)
    if re.fullmatch(r"\d+", buffer):
        return Token("INT", buffer, int(buffer), line_num)
    if buffer in {"True", "False", "true", "false"}:
        return Token("BOOLEAN", buffer, buffer.lower() == "true", line_num)
    if buffer in {"and", "or"}:
        return Token(buffer, buffer, None, line_num)
    if buffer in keywords:
        return Token(buffer, buffer, None, line_num)
    if re.fullmatch(r"[_A-Za-z]\w*", buffer):
        return Token("IDENTIFIER", buffer, buffer, line_num)
    return None


def scanner(source_code):
    """Convert source text to tokens. Returns an error string on bad input."""
    line_num = 0
    token_list = []
    in_comment = False
    i = 0
    operators = sorted(
        [
            ">=", "==", "<=", "!=", "**", "++", "--", "+=", "-=", "*=", "/=",
            ">", "=", "<", "!", "+", "-", "*", "/", "%", ".", ";", "{", "}",
            ",", "(", ")", "[", "]",
        ],
        key=len,
        reverse=True,
    )

    while i < len(source_code):
        if source_code.startswith("'''", i):
            in_comment = not in_comment
            i += 3
            continue
        if in_comment:
            if source_code[i] == "\n":
                line_num += 1
            i += 1
            continue

        current = source_code[i]
        if current.isspace():
            if current == "\n":
                line_num += 1
            i += 1
            continue

        if current == '"':
            start = i
            start_line = line_num
            i += 1
            escaped = False
            while i < len(source_code):
                char = source_code[i]
                if char == "\n" and not escaped:
                    return f"String from line {start_line} is NOT complete."
                if char == '"' and not escaped:
                    i += 1
                    break
                if char == "\\" and not escaped:
                    escaped = True
                else:
                    escaped = False
                i += 1
            else:
                return f"String from line {start_line} is NOT complete."
            lexeme = source_code[start:i]
            token = DFA(lexeme, start_line)
            if token is None:
                return f"A lexeme error occurred at line {start_line}."
            token_list.append(token)
            continue

        if current.isdigit():
            match = re.match(r"\d+(?:\.\d+)?", source_code[i:])
            lexeme = match.group(0)
            end = i + len(lexeme)
            if end < len(source_code) and (
                source_code[end].isalpha() or source_code[end] == "_" or source_code[end] == "."
            ):
                return f"A lexeme error occurred at line {line_num}."
            token_list.append(DFA(lexeme, line_num))
            i = end
            continue

        if current.isalpha() or current == "_":
            match = re.match(r"[_A-Za-z]\w*", source_code[i:])
            lexeme = match.group(0)
            token = DFA(lexeme, line_num)
            if token is None:
                return f"A lexeme error occurred at line {line_num}."
            token_list.append(token)
            i += len(lexeme)
            continue

        matched_operator = next((op for op in operators if source_code.startswith(op, i)), None)
        if matched_operator is not None:
            token_list.append(Token(matched_operator, matched_operator, None, line_num))
            i += len(matched_operator)
            continue

        return f"A lexeme error occurred at line {line_num}."

    if in_comment:
        return f"Comment from line {line_num} is NOT complete."
    return token_list


def is_prefix_operator(expression, i):
    op = expression[i].type
    if op == "!":
        return True
    if op not in {"+", "-"}:
        return False
    if i == 0:
        return True
    previous = expression[i - 1].type
    return previous in {
        "(", "+", "-", "*", "/", "%", "**", "=", "==", "!=", "<", "<=", ">", ">=",
        "and", "or", "!", ",", "+=", "-=", "*=", "/=",
    }


def find_break(expression, pattern, rightmost=True):
    depth = 0
    matches = []
    for i, token in enumerate(expression):
        if token.type == "(":
            depth += 1
            continue
        if token.type == ")":
            depth -= 1
            if depth < 0:
                raise SyntaxError("Unmatched closing parenthesis.")
            continue
        if depth != 0 or not re.fullmatch(pattern, token.type):
            continue
        if token.type in {"+", "-"} and is_prefix_operator(expression, i):
            continue
        matches.append(i)
    if depth != 0:
        raise SyntaxError("Unmatched opening parenthesis.")
    if not matches:
        return None
    return matches[-1] if rightmost else matches[0]


class AssignmentExpression:
    """An assignment expression evaluated against the Var_Stack it was parsed with."""

    def __init__(self, name, operator, expression, var_stack):
        self.name = name
        self.operator = operator
        self.expression = expression
        self.var_stack = var_stack


def parser(expression, var_stack=0):
    """Parse an expression into the interpreter's compact expression tree."""
    if not isinstance(var_stack, Var_Stack):
        var_stack = Var_Stack()
    if isinstance(expression, Token):
        expression = [expression]
    if not isinstance(expression, (list, tuple)):
        return expression
    expression = list(expression)
    if not expression:
        raise SyntaxError("An expression cannot be empty.")

    def has_outer_parentheses(expr):
        if len(expr) < 2 or expr[0].type != "(" or expr[-1].type != ")":
            return False
        depth = 0
        for index, token in enumerate(expr):
            if token.type == "(":
                depth += 1
            elif token.type == ")":
                depth -= 1
            if depth < 0:
                raise SyntaxError("Unmatched closing parenthesis.")
            if depth == 0 and index < len(expr) - 1:
                return False
        if depth != 0:
            raise SyntaxError("Unmatched opening parenthesis.")
        return True

    while has_outer_parentheses(expression):
        expression = expression[1:-1]
    if not expression:
        raise SyntaxError("An expression cannot be empty.")

    # Assignment is right-associative and only an identifier may be its target.
    assign_index = find_break(expression, r"(?:=|\+=|-=|\*=|/=)", rightmost=False)
    if assign_index is not None:
        if assign_index != 1 or expression[0].type != "IDENTIFIER":
            raise SyntaxError("The left side of an assignment must be a variable name.")
        if assign_index == len(expression) - 1:
            raise SyntaxError("Missing assigned value.")
        return AssignmentExpression(
            expression[0].raw_input,
            expression[assign_index].type,
            parser(expression[assign_index + 1 :], var_stack),
            var_stack,
        )

    # Support prefix and postfix increment/decrement (useful in for headers).
    if len(expression) == 2 and expression[0].type == "IDENTIFIER" and expression[1].type in {"++", "--"}:
        return AssignmentExpression(
            expression[0].raw_input,
            "+=" if expression[1].type == "++" else "-=",
            1,
            var_stack,
        )
    if len(expression) == 2 and expression[0].type in {"++", "--"} and expression[1].type == "IDENTIFIER":
        return AssignmentExpression(
            expression[1].raw_input,
            "+=" if expression[0].type == "++" else "-=",
            1,
            var_stack,
        )

    precedence = [
        ("binary", r"or", True),
        ("binary", r"and", True),
        ("binary", r"(?:==|!=)", True),
        ("binary", r"(?:<=|>=|<|>)", True),
        ("binary", r"[+\-]", True),
        ("binary", r"[*/%]", True),
        ("prefix", r"[-+!]", False),
        ("binary", r"\*\*", False),
    ]
    for kind, pattern, rightmost in precedence:
        if kind == "binary":
            selection = find_break(expression, pattern, rightmost=rightmost)
            if selection is not None:
                if selection == 0 or selection == len(expression) - 1:
                    raise SyntaxError("Missing operand for operator.")
                return [
                    parser(expression[:selection], var_stack),
                    expression[selection],
                    parser(expression[selection + 1 :], var_stack),
                ]
        elif expression and re.fullmatch(pattern, expression[0].type):
            if len(expression) == 1:
                raise SyntaxError("Missing operand for prefix operator.")
            return [expression[0], parser(expression[1:], var_stack)]

    if len(expression) == 1:
        token = expression[0]
        if token.type == "IDENTIFIER":
            return var_stack.access(token.raw_input)
        if token.type in {"INT", "FLOAT", "STRING", "BOOLEAN"}:
            return token.val
        raise SyntaxError(f"Unexpected token {token.raw_input!r} in expression.")
    raise SyntaxError("Could not parse expression.")


def evaluate(parse_tree):
    if isinstance(parse_tree, AssignmentExpression):
        value = evaluate(parse_tree.expression)
        operator = parse_tree.operator
        if operator != "=":
            old_value = parse_tree.var_stack.access(parse_tree.name)
            if operator == "+=":
                value = old_value + value
            elif operator == "-=":
                value = old_value - value
            elif operator == "*=":
                value = old_value * value
            elif operator == "/=":
                value = old_value / value
        parse_tree.var_stack.change(parse_tree.name, value)
        return parse_tree.var_stack.access(parse_tree.name)

    if isinstance(parse_tree, Token):
        return parse_tree.val
    if not isinstance(parse_tree, (list, tuple)):
        return parse_tree

    if len(parse_tree) == 3:
        left_tree, operator_token, right_tree = parse_tree
        op = operator_token.type if isinstance(operator_token, Token) else operator_token
        left = evaluate(left_tree)
        # Preserve normal short-circuit behavior for logical operators.
        if op == "and":
            return bool(left) and bool(evaluate(right_tree))
        if op == "or":
            return bool(left) or bool(evaluate(right_tree))
        right = evaluate(right_tree)
        operations = {
            "+": lambda: left + right,
            "-": lambda: left - right,
            "*": lambda: left * right,
            "/": lambda: left / right,
            "%": lambda: left % right,
            "**": lambda: left**right,
            "<=": lambda: left <= right,
            ">=": lambda: left >= right,
            ">": lambda: left > right,
            "<": lambda: left < right,
            "==": lambda: left == right,
            "!=": lambda: left != right,
        }
        if op not in operations:
            raise ValueError(f"Unsupported operator {op!r}.")
        return operations[op]()

    if len(parse_tree) == 2:
        operator_token, operand_tree = parse_tree
        op = operator_token.type if isinstance(operator_token, Token) else operator_token
        operand = evaluate(operand_tree)
        if op == "!":
            return not bool(operand)
        if op == "-":
            return -operand
        if op == "+":
            return +operand
    raise ValueError("Invalid parse tree.")


def evaluation(parse_tree):
    """Compatibility wrapper: retain the original failure sentinel."""
    try:
        return evaluate(parse_tree)
    except Exception:
        return "Failed to evaluate."


def print_run(statement):
    print(statement)
class Vexleaf_Callable:
    def __init__(self,name,parameter_list,source_code,var_stack=None,return_type=-4):
        self.name=name
        self.parameters=parameter_list
        self.in_program=source_code
        self.parent_var=var_stack or Var_Stack()
        self.out_type=return_type

    def call(self,arguments):
        #Run function by arguements list.
        if len(arguments)==self.arity():
             self.parent_var.push()
             for i in range(len(self.parameters)):
                 j=evaluate(parser(arguments[i],self.parent_var))
                 #Pass by evaluator.
                 self.parent_var.declare(self.parameters[i],DFA(j).type,j)
             try:
                 return Interpreter(self.in_program,self.parent_var,self.out_type).run()
             except Exception as error:
                 print(f"Runtime error: {error}")
                 return 1

    def arity(self):
        return len(self.parameters)

class Var_Stack:
    """Lexically scoped variables, stored in separate maps by declared type."""

    TYPE_NAMES = {
        "int": 0,
        "integer": 0,
        "boolean": 1,
        "bool": 1,
        "float": 2,
        "string": 3,
    }

    def __init__(self):
        self.__int_var_stack = [{}]
        self.__bool_var_stack = [{}]
        self.__float_var_stack = [{}]
        self.__string_var_stack = [{}]
        # Public language type order: int, boolean, float, string.
        self.__var_list = [
            self.__int_var_stack,
            self.__bool_var_stack,
            self.__float_var_stack,
            self.__string_var_stack,
        ]

    def push(self):
        for stack in self.__var_list:
            stack.append({})

    def pull(self):
        if len(self.__int_var_stack) == 1:
            raise IndexError("Cannot remove the global variable scope.")
        return [stack.pop() for stack in self.__var_list]

    @staticmethod
    def _type_index(type_value):
        if isinstance(type_value, str):
            type_value = Var_Stack.TYPE_NAMES.get(type_value.lower(), -1)
        if not isinstance(type_value, int) or type_value not in range(4):
            raise ValueError("Unknown variable type.")
        return type_value

    @staticmethod
    def _convert(value, type_index, default_on_error=False):
        """Convert to a declared type; declaration mismatches use that type's default."""
        defaults = {0: 0, 1: False, 2: 0.0, 3: ""}
        try:
            if type_index == 0:
                # int(float_value) deliberately truncates toward zero.
                return int(value)
            if type_index == 1:
                if isinstance(value, str):
                    normalized = value.strip().lower()
                    if normalized in {"true", "1"}:
                        return True
                    if normalized in {"false", "0", ""}:
                        return False
                    raise ValueError("Not a boolean literal")
                if isinstance(value, (int, float, bool)):
                    return bool(value)
                raise ValueError("Not a boolean value")
            if type_index == 2:
                return float(value)
            if type_index == 3:
                return "" if value is None else str(value)
        except (TypeError, ValueError, OverflowError):
            if default_on_error:
                return defaults[type_index]
            raise
        return defaults[type_index]

    def declare(self, name, type=0, val=None):
        if isinstance(name, Token):
            name = name.raw_input
        if not isinstance(name, str) or not name:
            raise ValueError("A variable must have a non-empty name.")
        type_index = self._type_index(type)
        defaults = {0: 0, 1: False, 2: 0.0, 3: ""}
        if val is None:
            converted = defaults[type_index]
        else:
            # Declarations are type-checked: a mismatched initializer gets
            # the declared type's default. int -> float is the one widening
            # conversion accepted at declaration time. Later assignments use
            # _convert(), which coerces to the variable's existing type.
            matches_declared_type = (
                (type_index == 0 and isinstance(val, int) and not isinstance(val, bool))
                or (type_index == 1 and isinstance(val, bool))
                or (type_index == 2 and isinstance(val, (int, float)) and not isinstance(val, bool))
                or (type_index == 3 and isinstance(val, str))
            )
            converted = (
                self._convert(val, type_index, default_on_error=True)
                if matches_declared_type
                else defaults[type_index]
            )

        # A declaration with the same name replaces only the current scope's
        # binding; outer bindings remain visible after the scope is popped.
        for stack in self.__var_list:
            stack[-1].pop(name, None)
        self.__var_list[type_index][-1][name] = converted
        return converted

    def is_empty(self):
        return not any(scope for stack in self.__var_list for scope in stack)

    def has(self, name):
        try:
            return self._find_binding(name)
        except NameError:
            return False

    def _find_binding(self, name):
        for scope_index in range(len(self.__int_var_stack) - 1, -1, -1):
            for type_index, stack in enumerate(self.__var_list):
                if name in stack[scope_index]:
                    return [scope_index, type_index, stack]
        raise NameError(
            f"Within this stack of blocks, variable {name} has not been declared."
        )

    def access(self, name):
        scope_index, _type_index, stack = self._find_binding(name)
        return stack[scope_index][name]

    def declared_type(self, name):
        _scope_index, type_index, _stack = self._find_binding(name)
        return ("int", "boolean", "float", "string")[type_index]

    def change(self, name, new_val, type=0):
        scope_index, type_index, stack = self._find_binding(name)
        # Historically type=0 was the default/infer-existing-type marker.
        if type not in (None, 0) and self._type_index(type) != type_index:
            raise TypeError(
                f"Variable {name} is declared as {self.declared_type(name)}, not {type}."
            )
        try:
            converted = self._convert(new_val, type_index, default_on_error=False)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError(
                f"Cannot assign {new_val!r} to {self.declared_type(name)} variable {name}."
            ) from error
        stack[scope_index][name] = converted
        return converted


class _BreakSignal(Exception):
    pass


class _ContinueSignal(Exception):
    pass

#Start AI code 6.
class Interpreter:
    """Statement executor for declarations, assignments, blocks and control flow."""

    DECLARATION_TYPES = {"int": 0, "boolean": 1, "bool": 1, "float": 2, "string": 3}
    ASSIGNMENT_TYPES = {"=", "+=", "-=", "*=", "/="}

    def __init__(self, tokens, var_stack=None,return_type=-1):
        self.tokens = tokens
        self.var_stack = var_stack or Var_Stack()
        self.return_type=return_type
        self.return_val=None
        self.return_halt=False

    @staticmethod
    def _matching(tokens, start, opening="(", closing=")"):
        if start >= len(tokens) or tokens[start].type != opening:
            raise SyntaxError(f"Expected {opening!r}.")
        depth = 0
        for index in range(start, len(tokens)):
            if tokens[index].type == opening:
                depth += 1
            elif tokens[index].type == closing:
                depth -= 1
                if depth == 0:
                    return index
        raise SyntaxError(f"Missing matching {closing!r}.")

    def _statement_end(self, start, limit):
        """Return the token index immediately after one complete statement."""
        if start >= limit:
            return limit
        kind = self.tokens[start].type
        if kind == "{":
            return self._matching(self.tokens[:limit], start, "{", "}") + 1
        if kind in {"if", "while", "for"}:
            if start + 1 >= limit or self.tokens[start + 1].type != "(":
                raise SyntaxError(f"Expected '(' after {kind}.")
            close = self._matching(self.tokens[:limit], start + 1)
            body_start = close + 1
            body_end = self._statement_end(body_start, limit)
            if kind == "if" and body_end < limit and self.tokens[body_end].type == "else":
                return self._statement_end(body_end + 1, limit)
            return body_end

        paren_depth = 0
        bracket_depth = 0
        for index in range(start, limit):
            token_type = self.tokens[index].type
            if token_type == "(":
                paren_depth += 1
            elif token_type == ")":
                paren_depth -= 1
            elif token_type == "[":
                bracket_depth += 1
            elif token_type == "]":
                bracket_depth -= 1
            elif token_type == ";" and paren_depth == 0 and bracket_depth == 0:
                return index + 1
        return limit

    @staticmethod
    def _split_for_header(header_tokens):
        pieces = []
        start = 0
        depth = 0
        for index, token in enumerate(header_tokens):
            if token.type == "(":
                depth += 1
            elif token.type == ")":
                depth -= 1
            elif token.type == ";" and depth == 0:
                pieces.append(header_tokens[start:index])
                start = index + 1
        pieces.append(header_tokens[start:])
        if len(pieces) != 3:
            raise SyntaxError("A for loop requires initializer; condition; update.")
        return pieces

    def _evaluate_tokens(self, expression_tokens):
        if not expression_tokens:
            raise SyntaxError("An expression cannot be empty.")
        tree = parser(expression_tokens, self.var_stack)
        try:
            return evaluate(tree)
        except Exception as error:
            raise RuntimeError(str(error)) from error

    def _execute_simple(self, statement_tokens):
        tokens = list(statement_tokens)
        if tokens and tokens[-1].type == ";":
            tokens.pop()
        if not tokens:
            return None

        first = tokens[0].type
        if first == "print":
            if len(tokens) == 1:
                raise SyntaxError("print requires an expression.")
            value = self._evaluate_tokens(tokens[1:])
            print_run(value)
            return value

        if first in self.DECLARATION_TYPES:
            if len(tokens) < 2 or tokens[1].type != "IDENTIFIER":
                raise SyntaxError(f"Expected a variable name after {tokens[0].raw_input}.")
            name = tokens[1].raw_input
            if len(tokens) == 2:
                initial_value = None
            elif tokens[2].type == "=":
                if len(tokens) == 3:
                    raise SyntaxError(f"Missing initial value for {name}.")
                initial_value = self._evaluate_tokens(tokens[3:])
            else:
                raise SyntaxError(f"Unexpected token {tokens[2].raw_input!r} in declaration.")
            return self.var_stack.declare(name, self.DECLARATION_TYPES[first], initial_value)

        if first == "break":
            raise _BreakSignal()
        if first == "continue":
            raise _ContinueSignal()
        if first == "return":
            self.return_halt=True
            self.return_val= self._evaluate_tokens(tokens[1:]) if len(tokens) > 1 else None
            return self.return_val


        # Assignment is an expression, so the same parser path is used by
        # regular statements, for-loop initializers, and for-loop updates.
        if first == "IDENTIFIER" or first in {"++", "--"}:
            result = self._evaluate_tokens(tokens)
            return result
        raise SyntaxError(f"Unexpected token {tokens[0].raw_input!r}.")

    def _execute_statement(self, start, limit):
        if start >= limit:
            return limit
        token_type = self.tokens[start].type
        if token_type == ";":
            return start + 1
        if token_type=="Block":
            label=[self.tokens[i].type for i in range(start,start+4)]
            types={"int":0,"boolean":1,"float":2,"string":3}
            try:
                type_index=types[label[1].type]
            except:
                type_index=-4
            if label[-1]!="(":
                raise SyntaxError("The parameters are required.")
            parameter_end=self._matching(self.tokens[:limit],start)
            i=start+5
            parameters=[]
            while i<=parameter_end:
                if self.tokens[i].type=="IDENTIFIER":
                    parameters.append(self.tokens[i].raw_input)
            function_end=self._matching(self.tokens[:limit], start, "{", "}")
            if self.tokens[parameter_end+1].type!="{":
                raise SyntaxError("This function failed to open.")
            function_block=self.tokens[parameter_end+1:function_end+1]
            call_elegible[label[-2]]=Vexleaf_Callable(label[-2],parameters,function_block,self.var_stack,type_index)
            return function_end+1





        if token_type == "{":
            close = self._matching(self.tokens[:limit], start, "{", "}")
            self.var_stack.push()
            try:
                index = start + 1
                while index < close:
                    next_index = self._execute_statement(index, close)
                    if next_index <= index:
                        print("Interpreter made no progress in block.")
                        exit()
                    index = next_index
            finally:
                self.var_stack.pull()
            return close + 1

        if token_type in {"if", "while", "for"}:
            if start + 1 >= limit or self.tokens[start + 1].type != "(":
                exit(print(f"Expected '(' after {token_type}."))
            header_close = self._matching(self.tokens[:limit], start + 1)
            header = self.tokens[start + 2 : header_close]
            body_start = header_close + 1
            body_end = self._statement_end(body_start, limit)

            if token_type == "if":
                condition = self._evaluate_tokens(header)
                if bool(condition):
                    self._execute_statement(body_start, body_end)
                elif body_end < limit and self.tokens[body_end].type == "else":
                    else_start = body_end + 1
                    else_end = self._statement_end(else_start, limit)
                    self._execute_statement(else_start, else_end)
                if body_end < limit and self.tokens[body_end].type == "else":
                    return self._statement_end(body_end + 1, limit)
                return body_end

            if token_type == "while":
                while bool(self._evaluate_tokens(header)) and not self.return_halt:
                    try:
                        self._execute_statement(body_start, body_end)
                    except _ContinueSignal:
                        continue
                    except _BreakSignal:
                        break
                return body_end

            # for loop: a dedicated scope keeps an initializer declaration
            # local to the loop and is removed after the loop completes.
            initializer, condition_tokens, update = self._split_for_header(header)
            self.var_stack.push()
            try:
                if initializer:
                    self._execute_simple(initializer)
                while not condition_tokens or bool(self._evaluate_tokens(condition_tokens))and not self.return_halt:
                    should_break = False
                    try:
                        self._execute_statement(body_start, body_end)
                    except _ContinueSignal:
                        pass
                    except _BreakSignal:
                        should_break = True
                    if should_break:
                        break
                    if update:
                        self._evaluate_tokens(update)
            finally:
                self.var_stack.pull()
            return body_end

        end = self._statement_end(start, limit)
        self._execute_simple(self.tokens[start:end])
        return end

    def run(self):
        index = 0
        while index < len(self.tokens):
            next_index = self._execute_statement(index, len(self.tokens))
            if next_index <= index:
                raise RuntimeError("Interpreter made no progress.")
            index = next_index
            if self.return_halt:
                try:
                    if self.return_type==0:
                        return int(self.return_val)
                    if self.return_type==1:
                        return bool(self.return_val)
                    if self.return_type==2:
                        return float(self.return_val)
                    if self.return_type==3:
                        return f"{self.return_val}"
                finally:
                    return None

        return None


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if len(argv) != 2:
        print("Usage: python vexleaf.py <source-file>")
        return 1

    try:
        with open(argv[1], "r", encoding="utf-8") as in_file:
            source_tokens = scanner(in_file.read())
    except OSError as error:
        print(f"Could not open source file: {error}")
        return 1

    if isinstance(source_tokens, str):
        print(source_tokens)
        return 1


    try:
        Interpreter(source_tokens).run()
    except Exception as error:
        print(f"Runtime error: {error}")
        return 1
    return 0
#End AI patch and upgrade 6.

if __name__ == "__main__":
    sys.exit(main())
