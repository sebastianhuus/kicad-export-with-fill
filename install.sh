#!/bin/bash
#
# Install kicad-export-pdf to PATH via symlink
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BINARY_NAME="kicad-export-pdf"
SOURCE_PATH="$SCRIPT_DIR/$BINARY_NAME"

# Determine install location
if [[ -d "$HOME/.local/bin" ]]; then
    INSTALL_DIR="$HOME/.local/bin"
elif [[ -w "/usr/local/bin" ]]; then
    INSTALL_DIR="/usr/local/bin"
else
    INSTALL_DIR="$HOME/.local/bin"
    mkdir -p "$INSTALL_DIR"
fi

INSTALL_PATH="$INSTALL_DIR/$BINARY_NAME"

echo "Installing $BINARY_NAME..."
echo "  Source: $SOURCE_PATH"
echo "  Target: $INSTALL_PATH"

# Remove existing symlink or file
if [[ -L "$INSTALL_PATH" ]]; then
    rm "$INSTALL_PATH"
elif [[ -e "$INSTALL_PATH" ]]; then
    echo "Error: $INSTALL_PATH exists and is not a symlink. Remove it manually." >&2
    exit 1
fi

# Create symlink
ln -s "$SOURCE_PATH" "$INSTALL_PATH"

echo "Done!"

# Check if install dir is in PATH
if [[ ":$PATH:" != *":$INSTALL_DIR:"* ]]; then
    echo ""
    echo "Note: $INSTALL_DIR is not in your PATH."
    echo "Add this to your ~/.zshrc or ~/.bashrc:"
    echo ""
    echo "  export PATH=\"$INSTALL_DIR:\$PATH\""
    echo ""
fi

echo ""
echo "Test with: $BINARY_NAME --help"
