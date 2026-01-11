#!/usr/bin/env python3
"""
KiCad PCB to PDF Exporter with Zone Fill

A CLI tool that exports KiCad PCB files to PDF after filling all zones.
Works with KiCad 9.x Python scripting API.

Drop-in replacement for:
    kicad-cli pcb export pdf --layers ... --mode-single --theme "board" ...

Usage:
    kicad-export-pdf board.kicad_pcb -o output.pdf
    kicad-export-pdf board.kicad_pcb -o output.pdf --layers F.Cu,B.Cu --theme board
"""

import argparse
import os
import sys
from pathlib import Path

try:
    import pcbnew
except ImportError:
    print("Error: pcbnew module not found.", file=sys.stderr)
    print("Make sure you're running this with KiCad's Python or have pcbnew in PYTHONPATH.", file=sys.stderr)
    print("", file=sys.stderr)
    print("On macOS, try:", file=sys.stderr)
    print("  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 kicad_export_pdf.py ...", file=sys.stderr)
    print("", file=sys.stderr)
    print("Or set KICAD_PYTHON:", file=sys.stderr)
    print("  export KICAD_PYTHON=/path/to/kicad/python3", file=sys.stderr)
    sys.exit(1)


# Common layer name mappings
LAYER_PRESETS = {
    "copper": ["F.Cu", "B.Cu"],
    "outer": ["F.Cu", "B.Cu", "F.SilkS", "B.SilkS", "F.Mask", "B.Mask", "Edge.Cuts"],
    "fab": ["F.Fab", "B.Fab", "Edge.Cuts"],
    "assembly": ["F.Fab", "B.Fab", "F.SilkS", "B.SilkS", "Edge.Cuts"],
    "all-copper": [],  # Will be populated dynamically
}


def get_layer_id(board, layer_name):
    """Get layer ID from layer name, handling different naming conventions."""
    # Try direct lookup first
    layer_id = board.GetLayerID(layer_name)
    if layer_id != -1:
        return layer_id

    # Try with underscore instead of dot
    alt_name = layer_name.replace(".", "_")
    layer_id = board.GetLayerID(alt_name)
    if layer_id != -1:
        return layer_id

    # Try standard layer constants
    layer_map = {
        "F.Cu": pcbnew.F_Cu,
        "B.Cu": pcbnew.B_Cu,
        "F.SilkS": pcbnew.F_SilkS,
        "B.SilkS": pcbnew.B_SilkS,
        "F.Mask": pcbnew.F_Mask,
        "B.Mask": pcbnew.B_Mask,
        "F.Paste": pcbnew.F_Paste,
        "B.Paste": pcbnew.B_Paste,
        "F.Fab": pcbnew.F_Fab,
        "B.Fab": pcbnew.B_Fab,
        "F.CrtYd": pcbnew.F_CrtYd,
        "B.CrtYd": pcbnew.B_CrtYd,
        "Edge.Cuts": pcbnew.Edge_Cuts,
        "Margin": pcbnew.Margin,
        "Dwgs.User": pcbnew.Dwgs_User,
        "Cmts.User": pcbnew.Cmts_User,
    }

    if layer_name in layer_map:
        return layer_map[layer_name]

    return -1


def get_all_copper_layers(board):
    """Get all enabled copper layer IDs from the board."""
    copper_layers = []
    for i in range(pcbnew.PCB_LAYER_ID_COUNT):
        if board.IsLayerEnabled(i) and pcbnew.IsCopperLayer(i):
            copper_layers.append(i)
    return copper_layers


def fill_zones(board, verbose=False):
    """Fill all zones on the board."""
    zones = board.Zones()
    zone_count = zones.size() if hasattr(zones, 'size') else len(list(zones))

    if zone_count == 0:
        if verbose:
            print("No zones found on board")
        return

    if verbose:
        print(f"Filling {zone_count} zones...")

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(zones)

    if verbose:
        print("Zone fill complete")


def get_color_settings(theme_name):
    """Get color settings by theme name."""
    try:
        settings_manager = pcbnew.GetSettingsManager()
        color_settings = settings_manager.GetColorSettings(theme_name)
        return color_settings
    except Exception:
        return None


def export_pdf(board, output_path, layers, opts, verbose=False):
    """Export the board to PDF."""
    output_path = Path(output_path).resolve()
    output_dir = output_path.parent
    output_name = output_path.stem

    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)

    pctl = pcbnew.PLOT_CONTROLLER(board)
    popt = pctl.GetPlotOptions()

    # Enable color mode (default is black & white)
    pctl.SetColorMode(True)

    # Set output directory
    popt.SetOutputDirectory(str(output_dir))

    # Configure plot options
    popt.SetPlotFrameRef(opts.get("frame", False))
    popt.SetPlotValue(opts.get("values", True))
    popt.SetPlotReference(opts.get("references", True))
    popt.SetDrillMarksType(pcbnew.DRILL_MARKS_FULL_DRILL_SHAPE)
    popt.SetMirror(opts.get("mirror", False))
    popt.SetNegative(opts.get("negative", False))
    popt.SetBlackAndWhite(opts.get("bw", False))

    # Single page mode (all layers on one page)
    if opts.get("mode_single", False):
        popt.m_PDFSingle = True

    # Color theme
    theme = opts.get("theme")
    if theme:
        color_settings = get_color_settings(theme)
        if color_settings:
            popt.SetColorSettings(color_settings)
            if verbose:
                print(f"Using color theme: {theme}")
        else:
            print(f"Warning: Color theme '{theme}' not found, using default", file=sys.stderr)

    if verbose:
        layer_names = [board.GetLayerName(lid) for lid in layers]
        print(f"Plotting {len(layers)} layers: {', '.join(layer_names)}")
        print(f"Output: {output_path}")
        if opts.get("mode_single"):
            print("Mode: single page (all layers combined)")

    # Open plot file - suffix is appended to board name: {boardname}-{suffix}.pdf
    # Use empty suffix so output is just {boardname}.pdf
    pctl.OpenPlotfile("", pcbnew.PLOT_FORMAT_PDF, "")

    # Plot each layer
    for layer_id in layers:
        pctl.SetLayer(layer_id)
        pctl.PlotLayer()

    pctl.ClosePlot()

    # Get the actual output filename from the plot controller
    actual_output = Path(pctl.GetPlotFileName())

    if verbose:
        print(f"PDF exported to: {actual_output}")

    # Rename to user's requested filename if different
    if actual_output.exists() and actual_output != output_path:
        actual_output.rename(output_path)
        actual_output = output_path

    return actual_output


def parse_layers(board, layer_arg):
    """Parse layer argument into list of layer IDs."""
    if not layer_arg:
        # Default: outer copper + silkscreen + edge cuts
        return [
            pcbnew.F_Cu, pcbnew.B_Cu,
            pcbnew.F_SilkS, pcbnew.B_SilkS,
            pcbnew.Edge_Cuts
        ]

    # Check for presets
    if layer_arg.lower() in LAYER_PRESETS:
        preset = layer_arg.lower()
        if preset == "all-copper":
            return get_all_copper_layers(board)
        layer_names = LAYER_PRESETS[preset]
    else:
        # Parse comma-separated layer names
        layer_names = [l.strip() for l in layer_arg.split(",")]

    # Convert names to IDs
    layer_ids = []
    for name in layer_names:
        layer_id = get_layer_id(board, name)
        if layer_id == -1:
            print(f"Warning: Unknown layer '{name}', skipping", file=sys.stderr)
        else:
            layer_ids.append(layer_id)

    return layer_ids


def main():
    parser = argparse.ArgumentParser(
        description="Export KiCad PCB to PDF with zone filling",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Layer presets:
  copper      F.Cu, B.Cu
  outer       F.Cu, B.Cu, F.SilkS, B.SilkS, F.Mask, B.Mask, Edge.Cuts
  fab         F.Fab, B.Fab, Edge.Cuts
  assembly    F.Fab, B.Fab, F.SilkS, B.SilkS, Edge.Cuts
  all-copper  All enabled copper layers

Examples:
  %(prog)s board.kicad_pcb -o board.pdf
  %(prog)s board.kicad_pcb -o board.pdf --layers F.Cu,B.Cu --theme board
  %(prog)s board.kicad_pcb -o board.pdf --layers outer --mode-single
  %(prog)s board.kicad_pcb -o board.pdf --no-fill
"""
    )

    parser.add_argument("input", help="Input .kicad_pcb file")
    parser.add_argument("-o", "--output", required=True, help="Output PDF file path")
    parser.add_argument("-l", "--layers",
                        help="Comma-separated layer names or preset (default: F.Cu,B.Cu,F.SilkS,B.SilkS,Edge.Cuts)")
    parser.add_argument("--no-fill", action="store_true",
                        help="Skip zone filling")
    parser.add_argument("--mode-single", action="store_true",
                        help="Generate single page with all layers (like kicad-cli --mode-single)")
    parser.add_argument("-t", "--theme",
                        help="Color theme name (e.g., 'board', 'wdark', 'wlight')")
    parser.add_argument("--mirror", action="store_true",
                        help="Mirror the output")
    parser.add_argument("--negative", action="store_true",
                        help="Negative plot")
    parser.add_argument("--bw", action="store_true",
                        help="Black and white output")
    parser.add_argument("--no-values", action="store_true",
                        help="Exclude component values")
    parser.add_argument("--no-refs", action="store_true",
                        help="Exclude reference designators")
    parser.add_argument("--frame", action="store_true",
                        help="Include border and title block")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Verbose output")

    args = parser.parse_args()

    # Validate input file
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: Input file not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    if not input_path.suffix.lower() == ".kicad_pcb":
        print(f"Warning: Input file doesn't have .kicad_pcb extension", file=sys.stderr)

    # Load board
    if args.verbose:
        print(f"Loading board: {input_path}")

    board = pcbnew.LoadBoard(str(input_path))

    if board is None:
        print(f"Error: Failed to load board: {input_path}", file=sys.stderr)
        sys.exit(1)

    # Fill zones
    if not args.no_fill:
        fill_zones(board, verbose=args.verbose)

    # Parse layers
    layers = parse_layers(board, args.layers)

    if not layers:
        print("Error: No valid layers to plot", file=sys.stderr)
        sys.exit(1)

    # Export options
    opts = {
        "mirror": args.mirror,
        "negative": args.negative,
        "bw": args.bw,
        "values": not args.no_values,
        "references": not args.no_refs,
        "frame": args.frame,
        "mode_single": args.mode_single,
        "theme": args.theme,
    }

    # Export
    output_file = export_pdf(board, args.output, layers, opts, verbose=args.verbose)

    if output_file.exists():
        print(f"Success: {output_file}")
    else:
        print(f"Error: Output file was not created", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
