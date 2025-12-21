import sys
import os
import subprocess

builtin_cmd = ["type", "echo", "exit", "pwd", "cd"]


def main():
    # REPL
    # run prompt indefinitely
    while True:
        # TODO: Uncomment the code below to pass the first stage
        sys.stdout.write("$ ")
        sys.stdout.flush()

        # Take user input.
        try:
            cmd = input()
        except EOFError:
            break


        args = parse_input(cmd)

        # skip empty inputs
        if not args:
            continue

        # Redirect stdout
        output_file = None
        error_file = None
        orig_stdout = sys.stdout
        orig_stderr = sys.stderr



        for arg in args:
            if arg in [">", "1>", ">>", "1>>", "2>", "2>>"]:

                filename = args[args.index(arg) + 1]

                args = args[:args.index(arg)]

                if arg in [">", "1>", ">>", "1>>"]:
                    mode = 'w'
                    if arg == ">>" or arg == "1>>":
                        mode = 'a'

                    output_file = open(filename, mode)
                    break

                elif arg in ["2>", "2>>"]:
                    mode = 'w'
                    if arg == "2>>":
                        mode = 'a'
                    error_file = open(filename, mode)
                    break

        try:
            if output_file:
                sys.stdout = output_file
            if error_file:
                sys.stderr = error_file

            execute_command(args)

        finally:

            sys.stdout = orig_stdout
            sys.stderr = orig_stderr

            if output_file:
                output_file.close()
            if error_file:
                error_file.close()


def execute_command(args):

    cmd = args[0]

    if cmd == 'exit':
        sys.exit(0)

    elif cmd == 'pwd':
        print(os.getcwd())

    elif cmd == "echo":
        print(" ".join(args[1:]))

    elif cmd == "type":
        if len(args) > 1:
            type_command(args[1])
        else:
            print("type: is missing argument")

    elif cmd == "cd":
        if len(args) > 1:
            path = args[1]
            path = os.path.expanduser(path)
            if os.path.exists(path):
                os.chdir(path)
            else:
                print(f"cd: {path}: No such file or directory")

    else:
        try:

            subprocess.run(args, stdout=sys.stdout, stderr=sys.stderr)
        except FileNotFoundError:
            print(f"{cmd}: command not found")


def parse_input(cmd):
    args = []
    buffer = ""
    in_single = False
    in_double = False
    backslash = False

    for chr in cmd:

        if backslash:
            backslash = False  # Reset the flag
            if in_double:
                # Inside double quotes, we are PICKY.
                # Check: Is char on special list?
                if chr in ['\\', '"']:
                    buffer += chr
                    # Special. Remove the \ and keep the char!

                else:
                    buffer += '\\' + chr
                    # Not special. Keep the \ and the char!

            else:
                # Outside quotes, we are NOT picky.
                # discard the \, keep the char.
                buffer += chr

            continue # Skip to the next loop

        # Check if char single quote and outside double quote?
        if chr == "'" and not in_double:
            in_single = not in_single
            continue                    # skip the quote

        # if we are in single quotes, we add everything including " and \
        if in_single:
            buffer += chr
            continue


        # if not in single quotes, check double quotes
        if chr == '"':
            in_double = not in_double
            continue    # skip adding the quote itself

        # Detect New Backslash
        # we are outside both quotes, if we are here
        # and \ triggers the "wait for next char" mode.
        if chr == '\\':
            backslash = True
            continue

        if chr == " " and not in_double:
            if buffer:
                args.append(buffer)
                buffer = ""
            continue

        buffer += chr

    if buffer:
        args.append(buffer)

    return args


def type_command(target):

    if target in builtin_cmd:
        print(f"{target} is a shell builtin")
        return

    path_env = os.environ.get("PATH","")
    paths = path_env.split(os.pathsep)

    # to make sure it run on both linux and windows
    extensions = ["", ".exe"]

    for directory in paths:
        for ext in extensions:
            full_path = os.path.join(directory, target + ext)
            if os.path.exists(full_path) and os.access(full_path, os.X_OK):
                print(f"{target} is {full_path}")
                return

    print(f"{target}: not found")


if __name__ == "__main__":
    main()
