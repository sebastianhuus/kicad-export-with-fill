#!/bin/bash
#
# Uninstall kicad-export-pdf symlink
#

BINARY_NAME="kicad-export-pdf"

# Check common locations
LOCATIONS=(
    "$HOME/.local/bin/$BINARY_NAME"
    "/usr/local/bin/$BINARY_NAME"
)

found=0
for path in "${LOCATIONS[@]}"; do
    if [[ -L "$path" ]]; then
        echo "Removing symlink: $path"
        rm "$path"
        found=1
    fi
done

if [[ $found -eq 0 ]]; then
    echo "No symlink found in common locations."
    exit 1
fi

echo "Done!"
