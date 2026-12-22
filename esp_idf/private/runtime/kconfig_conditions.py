"""Bounded postfix conditions over resolved SDK scalars and preliminary unknowns."""

import re

# Origin: Module Kconfig postfix-program policy; ADR 0017.
# Rationale: 4096 instructions bound validation/evaluation work; mirrored across languages and checked in tests.
ESP_IDF_CONDITION_LIMIT = 4096


def esp_idf_kconfig_matches(conditions, values, defer_unknown=False):
    """Evaluate every symbol in a reached group before reducing its conditions.

    None is the preliminary unknown value. Only an unequivocally true group
    selects dependencies; missing final symbols fail even in a true OR branch.
    """
    programs, missing, size = [], set(), 0
    for expression in conditions:
        if (
            not isinstance(expression, dict)
            or set(expression) != {"schema", "program"}
            or type(expression["schema"]) is not int
            or expression["schema"] != 1
        ):
            raise ValueError("Unsupported Kconfig condition schema")
        program = expression["program"]
        if not isinstance(program, list) or not program:
            raise ValueError("Kconfig condition requires a nonempty program")
        size += len(program)
        if size > ESP_IDF_CONDITION_LIMIT:
            raise ValueError(f"A dependency group's Kconfig conditions exceed {ESP_IDF_CONDITION_LIMIT} instructions")
        depth = 0
        for instruction in program:
            if not isinstance(instruction, list) or not instruction:
                raise ValueError("Invalid Kconfig condition instruction")
            op = instruction[0]
            if op == "equals" and len(instruction) == 3:
                symbol, expected = instruction[1:]
                if not isinstance(symbol, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", symbol):
                    raise ValueError("Invalid Kconfig condition symbol: " + repr(symbol))
                if type(expected) not in (bool, int, str):
                    raise ValueError("Kconfig equality requires a bool, int or string")
                if symbol not in values:
                    missing.add(symbol)
                depth += 1
            elif op == "not" and len(instruction) == 1 and depth >= 1:
                pass
            elif (
                op in ("all", "any")
                and len(instruction) == 2
                and type(instruction[1]) is int
                and 0 <= instruction[1] <= depth
            ):
                depth += 1 - instruction[1]
            else:
                raise ValueError("Invalid Kconfig condition operator or operands: " + repr(instruction))
        if depth != 1:
            raise ValueError("Kconfig condition must produce exactly one result")
        programs.append(program)
    if missing and not defer_unknown:
        raise ValueError("Unknown Kconfig condition: " + ", ".join(sorted(missing)))

    results = []
    for program in programs:
        stack = []
        for instruction in program:
            op = instruction[0]
            if op == "equals":
                symbol, expected = instruction[1:]
                actual = values.get(symbol)
                stack.append(None if symbol not in values else type(actual) is type(expected) and actual == expected)
            elif op == "not":
                value = stack.pop()
                stack.append(None if value is None else not value)
            else:
                count = instruction[1]
                operands = stack[-count:] if count else []
                if count:
                    del stack[-count:]
                decisive = False if op == "all" else True
                result = decisive if decisive in operands else None if None in operands else not decisive
                stack.append(result)
        results.append(stack[0])
    return all(result is True for result in results)
