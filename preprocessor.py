import sys


def tokenize(text):
    tokens = []
    i = 0
    n = len(text)

    while i < n:
        ch = text[i]

        # 1. Skip spaces, tabs, newlines
        if ch in " \n\t\r":
            i += 1

        # 2. Words (keywords, variable names, currency codes)
        elif ch.isalpha() or ch == "_":
            word = ""
            while i < n and (text[i].isalnum() or text[i] == "_"):
                word += text[i]
                i += 1
            tokens.append(word)

        # 3. Currency numbers (₹50000.00, $100.00)
        elif ch in "₹$€£":
            lit = ch
            i += 1
            while i < n and (text[i].isdigit() or text[i] == "."):
                lit += text[i]
                i += 1
            tokens.append(lit)

        # 4. Regular numbers (1001, 0.06)
        elif ch.isdigit():
            num = ""
            while i < n and (text[i].isdigit() or text[i] == "."):
                num += text[i]
                i += 1
            tokens.append(num)

        # 5. Strings ("account.txt")
        elif ch == '"':
            s = '"'
            i += 1
            while i < n and text[i] != '"':
                s += text[i]
                i += 1
            if i >= n:
                raise SyntaxError("Lexical Error: Unclosed string literal!")
            s += '"'
            i += 1
            tokens.append(s)

        # 6. Arrow operator '->'
        elif ch == "-" and i + 1 < n and text[i + 1] == ">":
            tokens.append("->")
            i += 2

        # 7. Single punctuation symbols (<, >, ;, =, +, *, ., &, (, ), {, }, ,)
        else:
            tokens.append(ch)
            i += 1

    return tokens


def peek(offset=0):
    global tokens, ptr
    if 0 <= ptr + offset < len(tokens):
        return tokens[ptr + offset]
    return None


def consume(expected=None):
    global tokens, ptr
    if expected is not None and expected != peek():
        print("This is a consume() error")
        print(f"Syntax Error: '{expected}' Expected, got '{peek()}'")
        print("ptr:", ptr, "| len(tokens):", len(tokens))
        sys.exit(1)
    val = peek()
    if val is None:
        print("Syntax Error: Unexpected end of input")
        sys.exit(1)
    ptr += 1
    return val


def parse_include():
    print("Starting parse_include")
    global result, libraries
    consume("#")
    consume("include")
    consume("<")
    string = ""
    while peek() != ">" and peek() is not None:
        string += consume()
    consume(">")
    if string in libraries:
        result += f"#include <{string}>\n"
    else:
        print(f"Error: Invalid Library {string}")
        sys.exit(1)


def parse_function(temp_symbol_table=None):
    print("Starting parse_function")
    global datatype_class, result, function_table, custom_type, primitive_type

    if temp_symbol_table is None:
        temp_symbol_table = {}

    return_type = consume()
    function_name = consume()
    resolved_return_type = custom_type.get(return_type, return_type)

    buffer = []
    function_table[function_name] = {
        "function_name": function_name,
        "return_type": resolved_return_type,
        "arguments": {},
    }

    local_sym_table = dict(temp_symbol_table)
    consume("(")

    while peek() != ")":
        if peek() is None:
            print(f"Error: Unclosed '(' in function {function_name}")
            sys.exit(1)
        if peek() == ",":
            consume(",")
            continue

        buffer.append(consume())
        print(f"consumed {buffer[-1]}")

        if len(buffer) == 2:
            arg_type, arg_name = buffer[0], buffer[1]
            if arg_type in custom_type:
                arg_type = custom_type[arg_type]
            elif arg_type not in primitive_type:
                print(f"Error: Unknown Data Type {arg_type} used in function {function_name}()")
                sys.exit(1)

            entry = {
                "datatype": arg_type,
                "identifier": arg_name,
                "datatype_class": datatype_class[arg_type],
            }
            function_table[function_name]["arguments"][arg_name] = entry
            local_sym_table[arg_name] = entry
            buffer = []

    if len(buffer) != 0:
        print("Error: Incomplete argument declaration in function", function_name, buffer)
        sys.exit(1)

    consume(")")

    if peek() not in ("{", ";"):
        print("Error: '{' or ';' expected in function", function_name, "got", peek())
        sys.exit(1)

    arg_items = list(function_table[function_name]["arguments"].items())
    argument_str = ", ".join(f"{info['datatype']} {name}" for name, info in arg_items)
    function_definition_str = f"{resolved_return_type} {function_name}({argument_str})"
    result += function_definition_str

    if peek() == "{":
        print("Here is the symbol table from parse_function:", local_sym_table)
        parse_struct(local_sym_table)
    elif peek() == ";":
        result += consume(";") + "\n"


def parse_rhs(symbol_table):
    print("starting parse_rhs")
    global datatype_class, custom_type, primitive_type

    buffer = []
    datatype_class_list = []

    while peek() is not None and peek() != ";":
        tok = peek()
        if tok in custom_type:
            mapped = custom_type[tok]
            buffer.append(mapped)
            datatype_class_list.append(datatype_class[mapped])
            consume()
        elif tok in primitive_type:
            buffer.append(tok)
            datatype_class_list.append(datatype_class[tok])
            consume()
        elif tok in symbol_table:
            buffer.append(tok)
            datatype_class_list.append(symbol_table[tok]["datatype_class"])
            consume()
        elif tok in "+-/*^()":
            buffer.append(consume())
        elif tok.isdigit() or tok.replace(".", "", 1).isdigit():
            buffer.append(consume())
            datatype_class_list.append("Number")
        else:
            buffer.append(consume())

    if peek() is None:
        print("Error: Expected ';'")
        print("Buffer:", buffer)
        sys.exit(1)

    buffer.append(consume(";"))
    print("data type class list:", datatype_class_list)

    if not datatype_class_list:
        return buffer, None

    first_class = datatype_class_list[0]
    if all(c == first_class for c in datatype_class_list):
        return buffer, first_class

    print("Buffer:", buffer)
    print("Error: Conflicting datatypes:", datatype_class_list)
    sys.exit(1)


def parse_custom(temp_symbol_table):
    print("starting parse_custom")
    global result, custom_type, primitive_type, datatype_class

    masked_datatype = consume()
    identifier = consume()

    if identifier in primitive_type:
        print(f"Error: Identifier '{identifier}' can't be a Data Type")
        sys.exit(1)

    actual_dt = custom_type[masked_datatype]
    dt_class = datatype_class[actual_dt]

    if peek() == ";":
        consume(";")
        temp_symbol_table[identifier] = {
            "datatype": actual_dt,
            "identifier": identifier,
            "datatype_class": dt_class,
        }
        result += f"{actual_dt} {identifier};\n"
    elif peek() == "=":
        consume("=")
        rhs_tokens, type_right = parse_rhs(temp_symbol_table)
        temp_symbol_table[identifier] = {
            "datatype": actual_dt,
            "identifier": identifier,
            "datatype_class": dt_class,
        }
        if dt_class == type_right:
            result += f"{actual_dt} {identifier} = {''.join(rhs_tokens)}\n"
        else:
            print(f"Error: Type mismatch ({dt_class} vs {type_right})")
            sys.exit(1)
    else:
        print("Error: ';' or '=' expected, got", peek())
        sys.exit(1)


def parse_custom_types():
    global custom_type, datatype_class
    consume("typedef")
    actual_datatype = consume()
    masked_datatype = consume()
    consume(";")
    custom_type[masked_datatype] = actual_datatype
    datatype_class[masked_datatype] = datatype_class[actual_datatype]


def parse_primitive(temp_symbol_table):
    global result, primitive_type, datatype_class

    data_type = consume()
    identifier = consume()

    if identifier in primitive_type:
        print(f"Error: Identifier '{identifier}' can't be a Data Type")
        sys.exit(1)

    dt_class = datatype_class[data_type]

    if peek() == ";":
        consume(";")
        temp_symbol_table[identifier] = {
            "datatype": data_type,
            "identifier": identifier,
            "datatype_class": dt_class,
        }
        result += f"{data_type} {identifier};\n"
    elif peek() == "=":
        consume("=")
        rhs_tokens, type_right = parse_rhs(temp_symbol_table)
        temp_symbol_table[identifier] = {
            "datatype": data_type,
            "identifier": identifier,
            "datatype_class": dt_class,
        }
        if dt_class == type_right:
            result += f"{data_type} {identifier} = {''.join(rhs_tokens)}\n"
        else:
            print(f"Error: Type mismatch ({dt_class} vs {type_right})")
            sys.exit(1)
    else:
        print("Error: ';' or '=' expected, got", peek())
        sys.exit(1)


def parse_assignment(symbol_table):
    global result, datatype_class
    print("Starting parse_assignment")

    identifier = consume()
    if identifier not in symbol_table:
        print(f"Variable '{identifier}' not initialised")
        sys.exit(1)

    if peek() == "=":
        consume("=")
        rhs_tokens, type_right = parse_rhs(symbol_table)
        type_left = symbol_table[identifier]["datatype_class"]
        if type_left == type_right:
            result += f"{symbol_table[identifier]['identifier']} = {''.join(rhs_tokens)}\n"
        else:
            print(
                f"Error: Type Mismatch. '{type_left}' datatype can't be assigned with '{type_right}' datatype"
            )
            sys.exit(1)
    else:
        print("Error: '=' Expected, got", peek())
        sys.exit(1)


def parse_struct(temp_symbol_table=None):
    print("Starting parse_struct")
    global result, primitive_type, custom_type

    if temp_symbol_table is None:
        temp_symbol_table = {}

    result += consume("{") + "\n"

    while peek() != "}" and peek() is not None:
        i = 0
        while peek(i) is not None:
            tok = peek(i)
            if tok in ("{", ";", "("):
                break
            i += 1

        delimiter = peek(i)
        if peek() in custom_type and delimiter == ";":
            parse_custom(temp_symbol_table)
        elif peek() in primitive_type and delimiter == ";":
            parse_primitive(temp_symbol_table)
        elif peek() in temp_symbol_table:
            parse_assignment(temp_symbol_table)
        elif peek() == "{":
            parse_struct(dict(temp_symbol_table))
            result += "\n"
        elif delimiter == "(":
            parse_function(temp_symbol_table)
        elif peek() == "typedef":
            parse_custom_types()
        else:
            print(f"Error: Unknown literal '{peek()}'")
            sys.exit(1)

    if peek() == "}":
        result += consume("}") + "\n"
    else:
        print("Error: '}' expected")
        sys.exit(1)


def super_parse():
    print("starting super_parse")
    global result, primitive_type, custom_type, symbol_table

    while peek() is not None:
        if peek() == "#":
            parse_include()
        elif peek() in custom_type or peek() in primitive_type:
            i = 0
            while peek(i) is not None and peek(i) not in (";", "("):
                i += 1
            delimiter = peek(i)
            if peek() in custom_type and delimiter == ";":
                parse_custom(symbol_table)
            elif peek() in primitive_type and delimiter == ";":
                parse_primitive(symbol_table)
            elif delimiter == "(":
                parse_function(symbol_table)
            else:
                result += consume()
        elif peek() == "{":
            parse_struct(dict(symbol_table))
        elif peek() == "typedef":
            parse_custom_types()
        else:
            result += consume()


def read_source_from_terminal():
    print("Choose input source:")
    print("1 - Read from a file path")
    print("2 - Paste code directly in terminal (type EOF on a new line to finish)")
    choice = input("Enter 1 or 2: ").strip()

    if choice == "1":
        file_path = input("Enter input file path: ").strip()
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        except OSError as e:
            print(f"Error reading file '{file_path}': {e}")
            sys.exit(1)
    elif choice == "2":
        print("Paste your code below:")
        lines = []
        while True:
            try:
                line = input()
            except EOFError:
                break
            if line.strip() == "EOF":
                break
            lines.append(line)
        return "\n".join(lines)
    else:
        print("Invalid choice. Please enter 1 or 2.")
        sys.exit(1)


def write_output_file(content):
    out_path = input("Enter output file name (default: output.c): ").strip()
    if not out_path:
        out_path = "output.c"
    try:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Saved translated output to '{out_path}'")
    except OSError as e:
        print(f"Error writing output file '{out_path}': {e}")
        sys.exit(1)


if __name__ == "__main__":
    source_code = read_source_from_terminal()
    result = ""
    tokens = tokenize(source_code)

    ptr = 0
    libraries = ["stdio.h", "stdlib.h"]
    custom_type = {}
    symbol_table = {}
    struct_table = {}
    function_table = {}
    primitive_type = ["int", "char", "float", "double"]
    datatype_class = {"int": "Number", "float": "Number", "double": "Number", "char": "Text"}
    currency_table = {"₹": "INR", "$": "USD"}

    super_parse()
    write_output_file(result)