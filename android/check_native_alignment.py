"""Check every ELF64 PT_LOAD alignment in native Android archive entries."""
import io
import struct
import sys
import zipfile
from pathlib import Path

def validate_elf(data,name):
    if len(data)<64 or data[:6]!=b'\x7fELF\x02\x01':
        raise ValueError('not a little-endian ELF64: '+name)
    if struct.unpack_from('<H',data,18)[0]!=183:
        raise ValueError('not ARM64: '+name)
    offset=struct.unpack_from('<Q',data,32)[0]
    size,count=struct.unpack_from('<HH',data,54)
    if size!=56 or not count or offset+size*count>len(data):
        raise ValueError('invalid ELF program header: '+name)
    loads=0
    for i in range(count):
        kind,flags,off,va,pa,fs,ms,alignment=struct.unpack_from('<IIQQQQQQ',data,offset+i*size)
        if kind==1:
            loads+=1
            if alignment<16384 or alignment&(alignment-1) or off%16384!=va%16384:
                raise ValueError('16KiB PT_LOAD alignment failed: '+name)
    if not loads:raise ValueError('no ELF load segments: '+name)

def verify(archive):
    count=0
    with zipfile.ZipFile(archive) as z:
        for n in z.namelist():
            if '/arm64-v8a/' in n and n.endswith('.so'):
                validate_elf(z.read(n),n)
                count+=1
    if count<2:raise ValueError('native libraries not found')
    print(f'{Path(archive).name}: {count} native ELF files have 16KiB-compatible load segments')
    return count

if __name__=='__main__':
    for archive in sys.argv[1:]:verify(archive)
