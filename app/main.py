import sys
import os
import subprocess
import readline

# --- Constants ---
BUILTIN_CMDS = ["type", "echo", "exit", "pwd", "cd", "history"]
history = []
history_write_count = 0

def handle_history(tokens):
    count = len(history)

    if len(tokens) > 1:
        if tokens[1] == "-r":
            # Check if path exists in tokens to avoid IndexError
            if len(tokens) < 3:
                print("history: missing argument for -r")
                return
            load_history_from_file(tokens[2])
            return

        elif tokens[1] in ['-w', '-a']:
            append = False if tokens[1] == '-w' else True
            save_history_to_file(tokens[2], append)
            return

        # If we are here, it wasn't -r, so it must be a number
        try:
            count = int(tokens[1])
        except ValueError:
            print(f"history: {tokens[1]}: number must be an integer")
            return

    start_index = max(1, len(history) - count + 1)

    for i, command in enumerate(history[-count:], start=start_index):
        print(f"    {i}  {command}")

def load_history_from_file(file_path):
    """Reads a file and appends its content to the global history list."""

    global history_write_count

    if not os.path.exists(file_path):
        print("history: no such file or directory")

    try:
        with open(file_path, "r") as f:
            for line in f:
                history.append(line.rstrip())
    except FileNotFoundError:
        pass

    history_write_count = len(history)

def save_history_to_file(file_path, append=False):
    global history_write_count
    mode = 'a' if append else 'w'

    try:
        with open(file_path, mode) as f:
            if append:
                new_commands = history[history_write_count:]
                for cmd in new_commands:
                    f.write(f"{cmd}\n")
                history_write_count = len(history)

            else:
                for cmd in history:
                    f.write(f"{cmd}\n")

                history_write_count = len(history)

    except Exception as e:
        print(f"Error writing history to {file_path}: {e}")

def persist_history():
    """Checks for HISTFILE and appends new history commands to it."""
    history_path = os.environ.get("HISTFILE")
    if history_path:
        save_history_to_file(history_path, append=True)

# --- Autocomplete Helpers ---

last_tab_text = ""
last_tab_matches = []
last_tab_count = 0

def complete(text, state):
    global last_tab_text, last_tab_matches, last_tab_count

    #1. Don't autocomplete arguments (Keep your shell clean)
    line = readline.get_line_buffer()
    if " " in line.lstrip():
        return None

    if text != last_tab_text:
        last_tab_text = text
        last_tab_matches = get_path_executables(text)
        last_tab_count = 0

    if not last_tab_matches:
        return None

    if len(last_tab_matches) == 1:
        if state == 0:
            return last_tab_matches[0] + " "
        return None

    lcp = get_longest_common_prefix(last_tab_matches)

    if len(lcp) > len(text):
        if state == 0:
            return lcp
        return None


    if state == 0:
        if last_tab_count == 0:
            # Press ring bell and preserve the text
            last_tab_count += 1
            sys.stdout.write("\a")
            sys.stdout.flush()
            return text
        else:
            # Show the list
            print()
            print("  ".join(last_tab_matches))

            # Reprint prompt and current line so user can keep typing
            sys.stdout.write(f"$ {line}")
            sys.stdout.flush()

            # Return longest common prefix
            return get_longest_common_prefix(last_tab_matches)

    return None


def get_path_executables(text):
    matches = []

    # 1. Builtins
    for cmd in BUILTIN_CMDS:
        if cmd.startswith(text):
            matches.append(cmd)

    # 2. Files in PATH
    path_env = os.environ.get("PATH", "")
    paths = path_env.split(os.pathsep) # This creates a LIST of strings (e.g. ['/bin', '/usr/bin'])

    for folder in paths: # Iterate over folders in the path folders list
        if os.path.exists(folder):  # filter out bad folders
            try:
                # Iterate over filenames in the folder/directory
                for file in os.listdir(folder):
                    # Filter the files that start with user input
                    if file.startswith(text):
                        full_file_path = os.path.join(folder, file) # Create a full path of the file
                        # Check if it's a valid executable file
                        if os.path.isfile(full_file_path) and os.access(full_file_path, os.X_OK):
                            if file not in matches:
                                matches.append(file) # add the file to the list

            except OSError:
                continue

    return sorted(list(set(matches)))


def get_longest_common_prefix(strings):
    """Helper to find the shared starting characters of a list of strings."""
    if not strings:
        return ""
    prefix = strings[0]
    for string in strings[1:]:
        while not string.startswith(prefix):
            prefix = prefix[:-1]
            if not prefix:
                return ""
    return prefix


def setup_readline():

    readline.set_completer(complete)
    readline.parse_and_bind("tab: complete")
    readline.set_completer_delims(" \t\n")


# --- Main Entry Point ---
def main():
    setup_readline()

    history_path = os.environ.get("HISTFILE")
    if history_path and os.path.exists(history_path):
        load_history_from_file(history_path)

    while True:
        #sys.stdout.write("$ ")
        #sys.stdout.flush()

        try:
            sys.stdout.flush()
            cmd = input("$ ")
            if cmd.strip() != "":
                history.append(cmd)
        except EOFError:
            persist_history()
            break
        except KeyboardInterrupt:
            print()
            continue

        # 1. Parse Input
        tokens = parse_input(cmd)

        if "|" in tokens:
            parse_pipeline(tokens)
            continue

        if not tokens:
            continue

        # 2. Handle Redirections
        # We separate the "plumbing" (opening files) from the "command"
        command_tokens, output_file, error_file = parse_redirections(tokens)

        # 3. Execution Context
        orig_stdout = sys.stdout
        orig_stderr = sys.stderr

        try:
            if output_file:
                sys.stdout = output_file
            if error_file:
                sys.stderr = error_file

            execute_command(command_tokens)

        finally:
            # 4. Cleanup
            sys.stdout = orig_stdout
            sys.stderr = orig_stderr

            if output_file:
                output_file.close()
            if error_file:
                error_file.close()


# --- Parsing Helpers ---

def parse_input(cmd):
    """
        Parses the input string into a list of arguments (tokens),
        handling single quotes, double quotes, and backslashes.
    """
    args = []
    buffer = ""
    in_single = False
    in_double = False
    backslash = False

    for chr in cmd:
        # Priority 1: Handle Pending Backlash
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

        # Priority 2: Single Quotes
        # Check if char single quote and outside double quote?
        if chr == "'" and not in_double:
            in_single = not in_single
            continue                    # skip the quote

        # if we are in single quotes, we add everything including " and \
        if in_single:
            buffer += chr
            continue

        # Priority 3: Double Quotes
        # if not in single quotes, check double quotes
        if chr == '"':
            in_double = not in_double
            continue    # skip adding the quote itself

        # Priority 4: Detect New Backslash
        # we are outside both quotes, if we are here
        # and \ triggers the "wait for next char" mode.
        if chr == '\\':
            backslash = True
            continue

        # Priority 5: Space Splitting
        if chr == " " and not in_double:
            if buffer:
                args.append(buffer)
                buffer = ""
            continue

        # Priority 6: Regular Character
        buffer += chr

    if buffer:
        args.append(buffer)

    return args


def parse_pipeline(tokens):
    # split commands
    commands = []
    current_cmd = []
    for token in tokens:
        if token == "|":
            commands.append(current_cmd)
            current_cmd = []
        else:
            current_cmd.append(token)
    commands.append(current_cmd)

    # the loop
    previous_read_fd = None
    pipeline_processes = []

    for i in range(len(commands[:-1])):
        cmd_token = commands[i]

        r, w = os.pipe()
        proc = run_pipeline_step(cmd_token, previous_read_fd, w)
        if proc: pipeline_processes.append(proc)

        os.close(w)
        if previous_read_fd is not None:
            os.close(previous_read_fd)

        previous_read_fd = r

    # the last command
    last_token = commands[-1]
    last_proc = run_pipeline_step(last_token, previous_read_fd, None)

    if previous_read_fd is not None:
        os.close(previous_read_fd)

    if last_proc:
        last_proc.communicate()


def run_pipeline_step(tokens, input_fd, output_fd):
    # Parse redirections (standard logic)
    cmd_clean, cmd_out, cmd_err = parse_redirections(tokens)

    # Determine if Builtin
    is_builtin = cmd_clean[0] in BUILTIN_CMDS

    # Execution Logic
    if is_builtin:
        # If output_fd is provided, we must hijack sys.stdout

        saved_stdout = sys.stdout
        saved_stderr = sys.stderr

        # Priority: Redirection File > Pipe > Screen
        if cmd_out:
            sys.stdout = cmd_out
        elif output_fd is not None:
            # We need to wrap the raw integer fd in a file object
            sys.stdout = os.fdopen(os.dup(output_fd), "w")

        if cmd_err: sys.stderr = cmd_err

        try:
            execute_command(cmd_clean)
        except Exception as e:
            print(f"Error: {e}")
        finally:
            # Restore everything
            if sys.stdout != saved_stdout and sys.stdout is not cmd_out:
                sys.stdout.close()  # Close the fdopen wrapper
            sys.stdout = saved_stdout
            sys.stderr = saved_stderr

            if cmd_out: cmd_out.close()
            if cmd_err: cmd_err.close()

    else:
        # External Command logic
        try:
            p = subprocess.Popen(
                cmd_clean,
                stdin=input_fd,
                stdout=output_fd if cmd_out is None else cmd_out,
                stderr=cmd_err
            )

            if cmd_out: cmd_out.close()
            if cmd_err: cmd_err.close()
            # We generally return the process object so we can wait on it later if needed
            return p
        except FileNotFoundError:
            print(f"{cmd_clean[0]}: command not found")
            return None

    return None


def parse_redirections(tokens):
    """
    Scans for redirection operators (>, >>, 2>, etc).
    Returns:
        - cleaned_tokens: The command list without redirection parts.
        - output_file: An open file object for stdout (or None).
        - error_file: An open file object for stderr (or None).
    """
    output_file = None
    error_file = None
    cleaned_tokens = tokens

    # Scan for operators
    for token in tokens:
        if token in [">", "1>", ">>", "1>>", "2>", "2>>"]:

            # The filename is strictly the next token
            try:
                op_index = tokens.index(token)
                filename = tokens[op_index + 1]

                # Remove the operator and filename from the command args
                cleaned_tokens = tokens[:op_index]
            except IndexError:
                break

            # Handle stdout (Write or Append)
            if token in [">", "1>", ">>", "1>>"]:
                mode = 'w'
                if token in [">>", "1>>"]:
                    mode = 'a'
                output_file = open(filename, mode)
                break

                # Handle stderr (Write or Append)
            elif token in ["2>", "2>>"]:
                mode = 'w'
                if token == "2>>":
                    mode = 'a'
                error_file = open(filename, mode)
                break

    return cleaned_tokens, output_file, error_file


# --- Execution Helpers ---

def execute_command(tokens):
    """
    Executes a clean list of tokens (builtins or external).
    """
    cmd = tokens[0]

    if cmd == 'exit':
        persist_history()
        sys.exit(0)

    elif cmd == 'pwd':
        print(os.getcwd())

    elif cmd == "echo":
        print(" ".join(tokens[1:]))

    elif cmd == "type":
        if len(tokens) > 1:
            type_command(tokens[1])
        else:
            print("type: is missing argument")

    elif cmd == "history":
        handle_history(tokens)

    elif cmd == "cd":
        if len(tokens) > 1:
            path = tokens[1]
            path = os.path.expanduser(path)
            if os.path.exists(path):
                os.chdir(path)
            else:
                print(f"cd: {path}: No such file or directory")

    else:
        try:
            subprocess.run(tokens, stdout=sys.stdout, stderr=sys.stderr)

        except FileNotFoundError:
            print(f"{cmd}: command not found")


def type_command(target):
    if target in BUILTIN_CMDS:
        print(f"{target} is a shell builtin")
        return

    path_env = os.environ.get("PATH", "")
    paths = path_env.split(os.pathsep)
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