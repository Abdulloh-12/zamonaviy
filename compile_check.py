"""Compile check without Windows registry issues."""
import sys
import py_compile
import os

def compile_bot():
    """Compile bot directory."""
    bot_dir = "bot"
    if not os.path.exists(bot_dir):
        print(f"Directory {bot_dir} not found")
        return False

    errors = []
    for root, dirs, files in os.walk(bot_dir):
        for file in files:
            if file.endswith(".py"):
                filepath = os.path.join(root, file)
                try:
                    py_compile.compile(filepath, doraise=True)
                    print(f"✓ {filepath}")
                except py_compile.PyCompileError as e:
                    errors.append(f"✗ {filepath}: {e}")
                    print(f"✗ {filepath}: {e}")

    if errors:
        print(f"\n{len(errors)} errors found")
        return False
    else:
        print(f"\n✓ All files compiled successfully")
        return True

if __name__ == "__main__":
    success = compile_bot()
    sys.exit(0 if success else 1)
