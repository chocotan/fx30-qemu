#!/usr/bin/env python3
"""Generate FX30 import-slot offsets from its own ELF relocation tables."""
import json
from pathlib import Path
from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parents[1]
GUEST = ROOT / 'runtime/analysis/menu-root/usr/lib'

def inspect(path):
    with path.open('rb') as stream:
        elf = ELFFile(stream)
        symbols = {s.name: s['st_value'] for s in elf.get_section_by_name('.dynsym').iter_symbols()
                   if s.name and s['st_shndx'] != 'SHN_UNDEF'}
        imports = {}
        for section in elf.iter_sections():
            if section['sh_type'] != 'SHT_RELA':
                continue
            names = elf.get_section(section['sh_link'])
            for reloc in section.iter_relocations():
                if reloc['r_info_sym']:
                    name = names.get_symbol(reloc['r_info_sym']).name
                    imports.setdefault(name, []).append(reloc['r_offset'])
        return {'symbols': symbols, 'imports': imports}

if __name__ == '__main__':
    data = {name: inspect(GUEST/name) for name in ('libgpe.so', 'libObj.so', 'appFw.so')}
    output = ROOT / 'guest/ui/fx30-layout.json'
    output.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
    print(output)
