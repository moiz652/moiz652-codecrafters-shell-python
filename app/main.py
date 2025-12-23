import sys
import os
import subprocess
import readline

# --- Constants ---
BUILTIN_CMDS = ["type", "echo", "exit", "pwd", "cd"]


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

    while True:
        sys.stdout.write("$ ")
        sys.stdout.flush()

        try:
            cmd = input()
        except EOFError:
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

    # Token Splitting
    try:
        index = tokens.index("|")
    except ValueError:
        return

    cmd1_tokens = tokens[:index]
    cmd2_tokens = tokens[index+1:]

    # Handle redirection for the Right command
    cmd2_clean, cmd2_out, cmd2_err = parse_redirections(cmd2_tokens)

    cmd1_is_builtins = cmd1_tokens[0] in BUILTIN_CMDS
    cmd2_is_builtins = cmd2_clean[0] in BUILTIN_CMDS


    # --- Case 1: Builtin | External (e.g., echo "hi" | wc) ---
    if cmd1_is_builtins:
        # Create the pipe manually
        read_fd, write_fd = os.pipe()

        # Run the builtin, redirecting sys.stdout to the write-end of the pipe
        with os.fdopen(write_fd, "w") as w:
            saved_stdout = sys.stdout
            sys.stdout = w
            try:
              execute_command(cmd1_tokens)
            finally:
                sys.stdout = saved_stdout

        # Run Right command

        try:
            # Input comes from p1. Output goes to file (if found) or default screen
            p2 = subprocess.Popen(cmd2_clean, stdin=read_fd, stdout=cmd2_out, stderr=cmd2_err)
            os.close(read_fd)
            p2.communicate()
        except FileNotFoundError:
            print(f"{cmd2_clean[0]}: command not found")


        if cmd2_out: cmd2_out.close()
        if cmd2_err: cmd2_err.close()


    # --- Case 2: External | Builtin (e.g., ls | type) ---
    elif cmd2_is_builtins:
        # Start left Command(External), capturing its output so it doesn't leak ot screen
        try:
            p1 = subprocess.Popen(cmd1_tokens, stdout=subprocess.PIPE )
        except FileNotFoundError:
            print(f"{cmd1_tokens[0]}: command not found")
            return

        # Start right command(Builtin)

        # We pass the redirect files if they exist (e.g. type ls > output.txt)
        saved_stdout = sys.stdout
        saved_stderr = sys.stderr
        if cmd2_out: sys.stdout = cmd2_out
        if cmd2_err: sys.stderr = cmd2_err

        try:
            execute_command(cmd2_clean)
        finally:
            sys.stdout = saved_stdout
            sys.stderr = saved_stderr
            if cmd2_out: cmd2_out.close()
            if cmd2_err: cmd2_err.close()

        # Cleanup left command
        # Close the pip to signal p1 that we are done reading
        p1.stdout.close()
        p1.wait()

    # --- Case 3: External | External (Existing Logic) ---

    else:
        # Start Left Command (Producer)
        try:
            p1 = subprocess.Popen(cmd1_tokens, stdout=subprocess.PIPE)
        except FileNotFoundError:
            print(f"{cmd1_tokens[0]}: command not found")
            return  # Stop here, don't try to run the second command

        # Start Right Command (Consumer)
        try:
            # Input comes from p1. Output goes to file (if found) or default screen
            p2 = subprocess.Popen(cmd2_clean, stdin=p1.stdout, stdout=cmd2_out, stderr=cmd2_err)
        except FileNotFoundError:
            print(f"{cmd2_clean[0]}: command not found")
            # Even if p2 fails, p1 is still running! We must close it.
            p1.stdout.close()
            return

        # Close the parent's copy of the pipe
        # This is crucial so p2 sees EOF when p1 finishes
        p1.stdout.close()

        # Wait for finish
        p2.communicate()

        # Close the files if parse_redirections opened them
        if cmd2_out: cmd2_out.close()
        if cmd2_err: cmd2_err.close()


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