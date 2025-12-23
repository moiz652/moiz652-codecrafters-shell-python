import sys
import os
import subprocess
import readline

# --- Constants & Globals ---
BUILTIN_CMDS = ["type", "echo", "exit", "pwd", "cd", "history"]
history = []
history_write_count = 0


# --- History Management ---

def handle_history(tokens):
    """
    Handles the 'history' command logic, including -r (read),
    -w (write), -a (append), and standard listing.
    """
    # 1. Handle Flags
    if len(tokens) > 1:
        flag = tokens[1]

        if flag == "-r":
            if len(tokens) < 3:
                print("history: missing argument for -r")
                return
            # Load explicitly (noisy error if missing)
            load_history_from_file(tokens[2], silent=False)
            return

        elif flag in ['-w', '-a']:
            if len(tokens) < 3:
                print(f"history: missing argument for {flag}")
                return

            append = (flag == '-a')
            save_history_to_file(tokens[2], append)
            return

    # 2. Determine Count (How many items to show)
    count = len(history)
    if len(tokens) > 1:
        try:
            count = int(tokens[1])
        except ValueError:
            print(f"history: {tokens[1]}: number must be an integer")
            return

    # 3. Print Loop
    # Calculate start index to ensure correct numbering (e.g., 98, 99, 100)
    start_index = max(1, len(history) - count + 1)

    for i, command in enumerate(history[-count:], start=start_index):
        print(f"    {i}  {command}")


def load_history_from_file(file_path, silent=True):
    """
    Reads a file and appends its content to the global history list.
    Args:
        silent (bool): If True, suppresses 'no such file' errors (useful for startup).
    """
    global history_write_count

    if not os.path.exists(file_path):
        if not silent:
            print("history: no such file or directory")
        return

    try:
        with open(file_path, "r") as f:
            for line in f:
                history.append(line.rstrip())
    except FileNotFoundError:
        pass

    # Sync: Mark all currently loaded commands as "saved"
    history_write_count = len(history)


def save_history_to_file(file_path, append=False):
    """Writes (overwrite) or appends the current history to a file."""
    global history_write_count
    mode = 'a' if append else 'w'

    try:
        with open(file_path, mode) as f:
            if append:
                # Only write new commands since the last save
                new_commands = history[history_write_count:]
                for cmd in new_commands:
                    f.write(f"{cmd}\n")
            else:
                # Write entire history
                for cmd in history:
                    f.write(f"{cmd}\n")

            # Update sync counter to current length
            history_write_count = len(history)

    except Exception as e:
        print(f"Error writing history to {file_path}: {e}")


def persist_history():
    """Checks for HISTFILE environment variable and saves pending history."""
    history_path = os.environ.get("HISTFILE")
    if history_path:
        save_history_to_file(history_path, append=True)


# --- Autocomplete Logic ---

last_tab_text = ""
last_tab_matches = []
last_tab_count = 0


def complete(text, state):
    """
    Callback function for readline autocomplete.
    Handles distinct 'tab' press states (first press vs second press).
    """
    global last_tab_text, last_tab_matches, last_tab_count

    # Prevent autocompleting arguments (keep shell clean)
    line = readline.get_line_buffer()
    if " " in line.lstrip():
        return None

    # Reset cache if text changed
    if text != last_tab_text:
        last_tab_text = text
        last_tab_matches = get_path_executables(text)
        last_tab_count = 0

    if not last_tab_matches:
        return None

    # Exact match: append space and return
    if len(last_tab_matches) == 1:
        if state == 0:
            return last_tab_matches[0] + " "
        return None

    # Check for Longest Common Prefix (partial completion)
    lcp = get_longest_common_prefix(last_tab_matches)
    if len(lcp) > len(text):
        if state == 0:
            return lcp
        return None

    # Multiple matches handling
    if state == 0:
        if last_tab_count == 0:
            # First tab: Ring bell
            last_tab_count += 1
            sys.stdout.write("\a")
            sys.stdout.flush()
            return text
        else:
            # Second tab: Show list
            print()
            print("  ".join(last_tab_matches))

            # Critical: Reprint prompt so user input flow isn't broken visually
            sys.stdout.write(f"$ {line}")
            sys.stdout.flush()

            return lcp

    return None


def get_path_executables(text):
    """Scans PATH and Builtins for executables matching 'text'."""
    matches = []

    # 1. Builtins
    for cmd in BUILTIN_CMDS:
        if cmd.startswith(text):
            matches.append(cmd)

    # 2. Files in PATH
    path_env = os.environ.get("PATH", "")
    paths = path_env.split(os.pathsep)

    for folder in paths:
        if os.path.exists(folder):
            try:
                for filename in os.listdir(folder):
                    if filename.startswith(text):
                        full_path = os.path.join(folder, filename)
                        # Check if executable
                        if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                            if filename not in matches:
                                matches.append(filename)
            except OSError:
                continue

    return sorted(list(set(matches)))


def get_longest_common_prefix(strings):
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


# --- Parsing Logic ---

def parse_input(cmd):
    """
    Parses input string into tokens, handling:
    - Single quotes (literal)
    - Double quotes (variable/backslash interpretation)
    - Backslash escapes
    """
    args = []
    buffer = ""
    in_single = False
    in_double = False
    backslash = False

    for char in cmd:
        # Priority 1: Handle Pending Backslash
        if backslash:
            backslash = False
            if in_double:
                # Inside double quotes, only escape specific chars
                if char in ['\\', '"', '$', '\n']:
                    buffer += char
                else:
                    buffer += '\\' + char
            else:
                # Outside quotes, escape strictly
                buffer += char
            continue

        # Priority 2: Single Quotes
        if char == "'" and not in_double:
            in_single = not in_single
            continue

        if in_single:
            buffer += char
            continue

        # Priority 3: Double Quotes
        if char == '"':
            in_double = not in_double
            continue

        # Priority 4: Detect New Backslash
        if char == '\\':
            backslash = True
            continue

        # Priority 5: Space Splitting
        if char == " " and not in_double:
            if buffer:
                args.append(buffer)
                buffer = ""
            continue

        # Priority 6: Regular Character
        buffer += char

    if buffer:
        args.append(buffer)

    return args


def parse_redirections(tokens):
    """
    Separates redirection operators (>, 2>, etc.) from the command arguments.
    """
    output_file = None
    error_file = None
    cleaned_tokens = tokens

    for token in tokens:
        if token in [">", "1>", ">>", "1>>", "2>", "2>>"]:
            try:
                op_index = tokens.index(token)
                filename = tokens[op_index + 1]
                cleaned_tokens = tokens[:op_index]
            except IndexError:
                break

            # Stdout (Write/Append)
            if token in [">", "1>", ">>", "1>>"]:
                mode = 'a' if '>>' in token else 'w'
                output_file = open(filename, mode)
                break

            # Stderr (Write/Append)
            elif token in ["2>", "2>>"]:
                mode = 'a' if '>>' in token else 'w'
                error_file = open(filename, mode)
                break

    return cleaned_tokens, output_file, error_file


# --- Execution Logic ---

def run_pipeline_step(tokens, input_fd, output_fd):
    cmd_clean, cmd_out, cmd_err = parse_redirections(tokens)
    is_builtin = cmd_clean[0] in BUILTIN_CMDS

    if is_builtin:
        # Handling builtins in a pipeline requires hijacking sys.stdout
        saved_stdout = sys.stdout
        saved_stderr = sys.stderr

        if cmd_out:
            sys.stdout = cmd_out
        elif output_fd is not None:
            # os.dup protects the original fd from being closed by the wrapper
            sys.stdout = os.fdopen(os.dup(output_fd), "w")

        if cmd_err: sys.stderr = cmd_err

        try:
            execute_command(cmd_clean)
        except Exception as e:
            print(f"Error: {e}")
        finally:
            # Restore streams
            if sys.stdout != saved_stdout and sys.stdout is not cmd_out:
                sys.stdout.close()
            sys.stdout = saved_stdout
            sys.stderr = saved_stderr

            if cmd_out: cmd_out.close()
            if cmd_err: cmd_err.close()
    else:
        # External Command
        try:
            p = subprocess.Popen(
                cmd_clean,
                stdin=input_fd,
                stdout=output_fd if cmd_out is None else cmd_out,
                stderr=cmd_err
            )

            # Parent must close the redirection files immediately
            # (Child process 'p' has its own handles now)
            if cmd_out: cmd_out.close()
            if cmd_err: cmd_err.close()
            return p
        except FileNotFoundError:
            print(f"{cmd_clean[0]}: command not found")
            return None

    return None


def parse_pipeline(tokens):
    # Split tokens by pipe '|'
    commands = []
    current_cmd = []
    for token in tokens:
        if token == "|":
            commands.append(current_cmd)
            current_cmd = []
        else:
            current_cmd.append(token)
    commands.append(current_cmd)

    # Execution Loop
    previous_read_fd = None
    pipeline_processes = []

    for i in range(len(commands[:-1])):
        cmd_token = commands[i]
        r, w = os.pipe()

        proc = run_pipeline_step(cmd_token, previous_read_fd, w)
        if proc: pipeline_processes.append(proc)

        # Parent Cleanup: Close write end, close old read end
        os.close(w)
        if previous_read_fd is not None:
            os.close(previous_read_fd)

        previous_read_fd = r

    # Last Command (Outputs to screen, not pipe)
    last_token = commands[-1]
    last_proc = run_pipeline_step(last_token, previous_read_fd, None)

    if previous_read_fd is not None:
        os.close(previous_read_fd)

    if last_proc:
        last_proc.communicate()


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


def execute_command(tokens):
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
        # Simple external command (no pipeline)
        try:
            subprocess.run(tokens, stdout=sys.stdout, stderr=sys.stderr)
        except FileNotFoundError:
            print(f"{cmd}: command not found")


# --- Main Entry Point ---

def main():
    setup_readline()

    # Load History on Startup (Silent mode)
    history_path = os.environ.get("HISTFILE")
    if history_path:
        load_history_from_file(history_path, silent=True)

    while True:
        try:
            sys.stdout.flush()
            # Readline handles prompt printing here
            cmd = input("$ ")

            if cmd.strip():
                history.append(cmd)

        except EOFError:
            # Handle CTRL+D
            persist_history()
            break
        except KeyboardInterrupt:
            # Handle CTRL+C
            print()
            continue

        # 1. Parse Input
        tokens = parse_input(cmd)
        if not tokens:
            continue

        # 2. Check for Pipelines
        if "|" in tokens:
            parse_pipeline(tokens)
            continue

        # 3. Handle Redirections (Single command)
        command_tokens, output_file, error_file = parse_redirections(tokens)

        # 4. Execution Context Setup
        orig_stdout = sys.stdout
        orig_stderr = sys.stderr

        try:
            if output_file:
                sys.stdout = output_file
            if error_file:
                sys.stderr = error_file

            execute_command(command_tokens)

        finally:
            # Cleanup
            sys.stdout = orig_stdout
            sys.stderr = orig_stderr

            if output_file:
                output_file.close()
            if error_file:
                error_file.close()


if __name__ == "__main__":
    main()