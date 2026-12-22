"""Pure, bounded Kconfig condition programs; no SDK or toolchain dependencies."""

# Origin: Module Kconfig postfix-program policy; ADR 0017.
# Rationale: 4096 instructions bound validation/evaluation work; mirrored across languages and checked in tests.
ESP_IDF_CONDITION_LIMIT = 4096

# Origin: Kconfig scalar-condition identifier grammar [A-Za-z_][A-Za-z0-9_]*.
# Rationale: ASCII lexical validation must match the runtime regex, without SDK loading.
_ESP_IDF_SYMBOL_START = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_"

def esp_idf_kconfig_program(condition):
    """Decode and validate one versioned postfix condition.

    Args:
        condition: Opaque condition string returned by esp_idf_kconfig helpers.

    Returns:
        A validated schema/program record for execution-time interpretation.
    """
    if type(condition) != "string":
        fail("Kconfig conditions must come from esp_idf_kconfig helpers")
    expression = json.decode(condition)
    if type(expression) != "dict" or sorted(expression.keys()) != ["program", "schema"] or type(expression["schema"]) != "int" or expression["schema"] != 1:
        fail("Unsupported Kconfig condition schema")
    program = expression["program"]
    if type(program) != "list" or not program or len(program) > ESP_IDF_CONDITION_LIMIT:
        fail("Kconfig condition requires 1.." + str(ESP_IDF_CONDITION_LIMIT) + " instructions")
    depth = 0
    for instruction in program:
        if type(instruction) != "list" or not instruction:
            fail("Invalid Kconfig condition instruction")
        op = instruction[0]
        if op == "equals" and len(instruction) == 3:
            symbol, expected = instruction[1], instruction[2]
            if type(symbol) != "string" or not symbol or symbol[0] not in _ESP_IDF_SYMBOL_START or any([char not in _ESP_IDF_SYMBOL_START + "0123456789" for char in symbol.elems()]):
                fail("Invalid Kconfig condition symbol: " + repr(symbol))
            if type(expected) not in ["bool", "int", "string"]:
                fail("Kconfig equality requires a bool, int or string")
            depth += 1
        elif op == "not" and len(instruction) == 1 and depth >= 1:
            pass
        elif op in ["all", "any"] and len(instruction) == 2 and type(instruction[1]) == "int" and instruction[1] >= 0 and depth >= instruction[1]:
            depth += 1 - instruction[1]
        else:
            fail("Invalid Kconfig condition operator or operands: " + repr(instruction))
    if depth != 1:
        fail("Kconfig condition must produce exactly one result")
    return expression

def _esp_idf_kconfig_encode(program):
    condition = json.encode(dict(schema = 1, program = program))
    esp_idf_kconfig_program(condition)
    return condition

def _esp_idf_kconfig_equals(symbol, value):
    """Compare a resolved symbol (without CONFIG_) with a typed scalar value."""
    return _esp_idf_kconfig_encode([["equals", symbol, value]])

def _esp_idf_kconfig_combine(conditions, operator):
    if type(conditions) not in ["list", "tuple"]:
        fail("Kconfig " + operator + " requires a list of conditions")
    program = []
    for condition in conditions:
        program.extend(esp_idf_kconfig_program(condition)["program"])
    return _esp_idf_kconfig_encode(program + [[operator, len(conditions)]])

def _esp_idf_kconfig_all_of(conditions):
    """Match every condition; the empty conjunction is true."""
    return _esp_idf_kconfig_combine(conditions, "all")

def _esp_idf_kconfig_any_of(conditions):
    """Match at least one condition; the empty disjunction is false."""
    return _esp_idf_kconfig_combine(conditions, "any")

def _esp_idf_kconfig_not(condition):
    """Negate a condition; preliminary unknowns remain unknown."""
    return _esp_idf_kconfig_encode(esp_idf_kconfig_program(condition)["program"] + [["not"]])

esp_idf_kconfig = struct(
    equals = _esp_idf_kconfig_equals,
    all_of = _esp_idf_kconfig_all_of,
    any_of = _esp_idf_kconfig_any_of,
    not_ = _esp_idf_kconfig_not,
)
