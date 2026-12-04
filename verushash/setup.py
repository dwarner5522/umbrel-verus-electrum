# The VerusHash module ElectrumX imports as "verushash". Built from the same portable sources as
# verus-datum-cli (src/, from VerusCoin/verushash-node with VerusHash 2.3), so hashes are the same
# on x86 and ARM and nothing depends on the CPU that built the image.
from setuptools import Extension, setup

setup(
    name='verushash',
    version='2.3.0',
    ext_modules=[Extension(
        'verushash',
        [
            'module.cpp',
            'src/verushash_core.cpp',
            'src/crypto/verus_hash.cpp',
            'src/crypto/verus_clhash_portable.cpp',
            'src/crypto/haraka_portable.c',
            'src/crypto/uint256.cpp',
            'src/crypto/utilstrencodings.cpp',
            'src/blake2b.c',
        ],
        include_dirs=['src', 'src/crypto', 'src/shims'],
        # the sources refuse to build without assertions, which Python builds turn off
        undef_macros=['NDEBUG'],
        # without -fno-strict-aliasing the compiler produces wrong hashes
        extra_compile_args=['-O2', '-fno-strict-aliasing', '-fexceptions', '-w'],
    )],
    zip_safe=False,
)
