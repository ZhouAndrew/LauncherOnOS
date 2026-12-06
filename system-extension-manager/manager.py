#!/usr/bin/python3
"""Manage installable system extensions and portable tools."""
import argparse
import sys
from pathlib import Path
import subprocess
import lifecycle


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gui', action='store_true', help='open the extension manager')
    ops = parser.add_mutually_exclusive_group()
    ops.add_argument('--build-package', action='store_true', help='optionally build a manager deb; does not install it')
    parser.add_argument('--output-dir', type=Path, default=Path.cwd() / 'dist', help='output folder for --build-package')
    ops.add_argument('--list', action='store_true', help='list extensions and actual package states')
    choices = [row['id'] for row in lifecycle.plugins()]
    ops.add_argument('--enable', metavar='ID', choices=choices, help='install the bundled extension deb')
    ops.add_argument('--update', metavar='ID', choices=choices, help='update an installed extension to a newer bundled version')
    ops.add_argument('--update-all', action='store_true', help='one-time upgrade installed outdated extensions, then manually review security updates')
    ops.add_argument('--disable', metavar='ID', choices=choices, help='uninstall the extension package')
    ops.add_argument('--build', metavar='ID', choices=choices, help='build pinned sources as a regular user, then install')
    ops.add_argument('--open', metavar='ID', choices=choices, help='open an extension or show its bundled add-on')
    args = parser.parse_args(argv)
    try:
        if args.build_package:
            lifecycle.build_manager_package(args.output_dir)
        elif args.list:
            for row in lifecycle.plugins():
                state = lifecycle.extension_state(row)['state'] if (row.get('kind') == 'portable' or row.get('kind') in lifecycle.ADDON_FILES) else lifecycle.state_text(row['package'])
                print(row['id'], row['name'], state, sep='\t')
        elif args.enable:
            lifecycle.change(args.enable, True)
        elif args.update:
            lifecycle.change(args.update, True, update=True)
        elif args.update_all:
            planned = lifecycle.update_all_plan()
            print('Installed extension updates:')
            for item, installed in planned:
                print('  {}: {} -> {}'.format(item['name'], installed, item['version']))
            if not planned:
                print('  None (disabled extensions stay disabled).')
            print('After these upgrades, a separate terminal will review security-only APT updates.')
            print('Kernel/NVIDIA/DKMS/firmware/boot packages remain protected; no scheduler is installed.')
            if not sys.stdin.isatty():
                raise ValueError('Update All requires an interactive terminal for explicit authorization.')
            if input('Type UPDATE ALL to proceed (anything else cancels): ').strip() == 'UPDATE ALL':
                lifecycle.update_all(include_security=True)
            else:
                print('Cancelled; no updates performed.')
        elif args.disable:
            lifecycle.change(args.disable, False)
        elif args.build:
            lifecycle.change(args.build, True, from_source=True)
        elif args.open:
            lifecycle.open_extension(args.open)
        else:
            lifecycle.show_gui()
        return 0
    except ImportError as exc:
        print('Error: GUI support is unavailable. Install python3-tk to use the desktop window. ' + str(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print('Error:', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
