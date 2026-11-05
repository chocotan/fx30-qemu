"""FX30 semantic ELF edits; adapted from a7c2-re (MIT), see SOURCES.md."""
import struct
from fx30_elf import Elf, RELA, sha256

APPFW_SHA256 = "72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883"


def adrp(instruction: bytes, pc: int, target: int) -> bytes:
    word, = struct.unpack("<I", instruction)
    if word & 0x9F000000 != 0x90000000:
        raise ValueError("expected ADRP")
    pages = ((target & ~0xFFF) - (pc & ~0xFFF)) >> 12
    if not -(1 << 20) <= pages < (1 << 20):
        raise ValueError("ADRP target is out of range")
    word = (word & 0x9F00001F) | ((pages & 3) << 29) | (((pages >> 2) & 0x7FFFF) << 5)
    return struct.pack("<I", word)


def add_low(instruction: bytes, target: int) -> bytes:
    word, = struct.unpack("<I", instruction)
    if word & 0xFFC00000 != 0x91000000:
        raise ValueError("expected unshifted ADD X immediate")
    return struct.pack("<I", (word & ~(0xFFF << 10)) | ((target & 0xFFF) << 10))


def apply_existing(original: bytes, stored: bytes, layout: dict,
                   edits: list[tuple[str, int, bytes]],
                   retargets: dict[int, int]) -> tuple[bytes, list[dict]]:
    """Apply explicit old-file edits and existing RELATIVE pointer retargets.

    Components return (reason, FILE offset, replacement bytes) and a mapping
    from old pointer-slot VA to its new target VA. Explicit edits target old
    file bytes or allocated RX chunks needing final PC-relative linking.
    Both the raw pointer and active RELA addend are updated at the actual table location.
    The storage manifest remains a description of the unconnected storage stage, not the final candidate.
    """
    if sha256(original) != APPFW_SHA256 or sha256(stored) != layout["output_sha256"]:
        raise ValueError("expected pinned original and unchanged storage stage")
    old, new = Elf(original), Elf(stored)
    changes = list(edits)
    for _, offset, replacement in changes:
        if offset < 0 or not replacement or offset + len(replacement) > len(stored):
            raise ValueError("out-of-range explicit semantic edit")
        if offset + len(replacement) > len(original) and not any(
                chunk["permission"] == "RX" and chunk["offset"] <= offset
                and offset + len(replacement) <= chunk["offset"] + chunk["size"]
                for chunk in layout["chunks"].values()):
            raise ValueError("new explicit edits must stay in an allocated RX chunk")
    found = set()
    for index, (slot, info, _) in enumerate(RELA.iter_unpack(old.rela_bytes)):
        if slot not in retargets:
            continue
        if slot in found or info != old.relative_type or index >= old.relative_count:
            raise ValueError("retarget requires one symbol-free RELATIVE in the old prefix")
        target = retargets[slot]
        if not new.mapped(target):
            raise ValueError("retarget points outside mapped memory")
        found.add(slot)
        value = struct.pack("<Q", target)
        changes.append((f"pointer slot {slot:#x}", old.file_offset(slot, 8), value))
        changes.append((f"active RELA addend for {slot:#x}", new.rela_off + index * RELA.size + 16, value))
    if found != set(retargets):
        raise ValueError("a requested old RELATIVE pointer was not found")
    metadata = [(entry["offset"], entry["offset"] + entry["size"])
                for entry in layout["original_metadata_whitelist"]]
    records = []
    result = bytearray(stored)
    end = 0
    for reason, offset, replacement in sorted(changes, key=lambda entry: entry[1]):
        size = len(replacement)
        if not size or offset < end or offset + size > len(stored):
            raise ValueError("empty, overlapping or out-of-range semantic edit")
        if any(offset < stop and start < offset + size for start, stop in metadata):
            raise ValueError("semantic edit overlaps storage metadata")
        if offset < len(original) and stored[offset:offset + size] != original[offset:offset + size]:
            raise ValueError("semantic edit does not start from original bytes")
        before = stored[offset:offset + size]
        result[offset:offset + size] = replacement
        records.append({"reason": reason, "offset": offset, "before": before.hex(),
                        "after": replacement.hex()})
        end = offset + size
    return bytes(result), records
