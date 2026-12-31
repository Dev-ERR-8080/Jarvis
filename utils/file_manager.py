import os
import shutil
from pathlib import Path

# --- Configuration ---
# Define a safe base directory (e.g., your Documents folder) 
# to constrain Jarvis's actions and prevent accidental system file deletion.
# You might want to get this path from an environment variable or config file.

print(f"Home Path: {[Path.home()]}")
BASE_DIR = str(Path.home() / "Downloads") 
print(f"Base directory set to: {BASE_DIR}")
# Ensure the base directory exists
os.makedirs(BASE_DIR, exist_ok=True)
print(f"File manager operating from base directory: {BASE_DIR}")

def resolve_path(relative_path: str) -> Path:
    """Resolves a path relative to the base directory and ensures it's safe."""
    resolved = Path(BASE_DIR) / relative_path
    
    # 🚨 SECURITY CHECK: Prevent path traversal (e.g., user inputting ../../Windows)
    if not str(resolved).startswith(BASE_DIR):
        raise PermissionError("Access denied: Operation outside designated base directory.")
    
    return resolved

def create_directory(dir_name: str) -> str:
    """Creates a new directory."""
    try:
        new_dir = resolve_path(dir_name)
        new_dir.mkdir(parents=True, exist_ok=True)
        return f"✅ Created directory: {dir_name}"
    except Exception as e:
        return f"❌ Failed to create directory {dir_name}: {e}"

def list_directory_contents(dir_name: str = ".") -> str:
    """Lists files and folders in a directory."""
    try:
        target_dir = resolve_path(dir_name)
        if not target_dir.is_dir():
            return f"❌ Error: {dir_name} is not a directory."
        
        contents = [f.name + ('/' if f.is_dir() else '') for f in target_dir.iterdir()]
        
        if not contents:
            return f"The directory {dir_name} is empty."
        
        return f"Contents of {dir_name}: {', '.join(contents)}"
        
    except Exception as e:
        return f"❌ Failed to list contents of {dir_name}: {e}"

def move_file_or_dir(source_path: str, destination_path: str) -> str:
    """Moves or renames a file/directory."""
    try:
        src = resolve_path(source_path)
        dst = resolve_path(destination_path)
        
        if not src.exists():
            return f"❌ Error: Source file/directory not found: {source_path}"
        
        shutil.move(str(src), str(dst))
        return f"✅ Successfully moved {source_path} to {destination_path}"
    except Exception as e:
        return f"❌ Failed to move {source_path}: {e}"

def delete_file_or_dir(target_path: str) -> str:
    """Deletes a file or recursively deletes a directory."""
    try:
        target = resolve_path(target_path)
        
        if not target.exists():
            return f"❌ Error: File or directory not found: {target_path}"
        
        if target.is_dir():
            shutil.rmtree(str(target)) # Deletes directory and all contents
            return f"✅ Successfully deleted directory and contents: {target_path}"
        else:
            os.remove(str(target)) # Deletes single file
            return f"✅ Successfully deleted file: {target_path}"
            
    except Exception as e:
        return f"❌ Failed to delete {target_path}: {e}"