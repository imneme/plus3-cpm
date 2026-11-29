"""classics.py: classic CP/M software for the tests and the classics card, fetched from where it lives and never kept
in this repository: HI-TECH C V3.09 (agn453/HI-TECH-Z80-C, the maintained freeware release) and R.T. Russell's BBC
BASIC (Z80) (rtrussell/BBCZ80). Each source is pinned to a commit, and each file to its SHA-256, so what the tests
run is exactly what was checked; a changed or unreachable file makes the tests that need it skip, saying why.
Fetched files are kept in build/classics/.

    hitech() -> {CP/M name: bytes}     the compiler, as a CP/M disk wants it (C309-21.COM as C.COM)
    bbcbasic() -> {CP/M name: bytes}   BBCBASIC.COM and its own test programs
    licences() -> {name: text}         HI-TECH's and R.T. Russell's terms, to go beside them on a disk

Their terms: HI-TECH C "is provided free of charge for any use, private or commercial, strictly as-is ... providing
you acknowledge that the copyright to this software remains with HI-TECH Software"; BBC BASIC (Z80) is under the
zlib licence, (c) 2024 Richard T. Russell. Neither is part of plus3-cpm.
"""
import hashlib
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parent.parent / 'build' / 'classics'


class Unavailable(Exception):
    """A file couldn't be fetched, or isn't the one pinned."""


HITECH_COMMIT = 'bd1bd7326d789535c8aa557fd3f7c01283cce6fe'
HITECH_FILES = {'dist/$EXEC.COM': 'a6e97b01a4d335402924ac78a315bf829e0444d062253bc136efece398e53962', 'dist/AM9511.H': 'a86f49a9900f3e54b23391413aa03c1871a2829ed9fd87afbf843ada92b3c507', 'dist/ASSERT.H': '8e4f61afa83413f48a1c92231dcc64e132f58504eb6578e1e08b798b46832195', 'dist/C-ORIG.COM': '4524db8e8b2ffaccc5078e4837b1790ec96d86a936fe8d807477a4a661e8b65a', 'dist/C309-21.COM': 'ccdf409accdd7fe39066da11bbffb2535e323c27eb1c61a6d0ac8e39e304f9bd', 'dist/C309.COM': 'ffe51eda1122c3e6d651074201ab6e6a86acdd7122c932fcfca3317b69cdebc9', 'dist/CGEN.COM': '17b81739257b46d7965ac184ced55bdfc4bf20fba24965c1d739fc24e59649e0', 'dist/CONIO.H': '80bf7b6f72efdf043e6a703e47db06095254cb1deffb35d348994059ed3048b7', 'dist/CPM.H': 'b250c98fc2ddbfc7299b620635a699ee0d98a88913cdf0f7c4c955eac6053f03', 'dist/CPP.COM': '9433e4ca897ba04be02b6347e8edf12dac2ecce2e81950e3cc72bc99eaa5b298', 'dist/CREF.COM': '733d44124eb58290e744cf789e89691e0cabeb78302504e5db9aa8e4a38fdd29', 'dist/CRTCPM.OBJ': 'b4c0996a5950e3ebcea6bdb7d78c3b7b0b2ff2cc44108cc3bd14ca27d5007b04', 'dist/CTYPE.H': '80110258bdde1674a9e92e14f25fae961f6e5df13f8bdecb261253eb1f7d9783', 'dist/DEBUG.COM': '0660dfad0ddfd71868679d1b6fff4d31a2e88a88f8b7a934ea072fd2173fee46', 'dist/DEHUFF.COM': '54b107d37e9a12a9198ed23b28cd1d29bfb743aefd31ab3e9b34ff3a049a9d34', 'dist/DRTCPM.OBJ': '650c38f15e14520fcfc33a02fd013fb3b6a380a6fd76dc4d1a9797be31e33072', 'dist/EXEC.H': 'a8ccf07c3d82a88ca25467238049479b7c30837f6f583e0e16267cda68e2c5dd', 'dist/FLOAT.H': '2ac613b5df0f6aacc6793d952552bd069d3ff68586473515043ce372c98229b1', 'dist/HITECH.H': '8b2ddad88b32861341169cb8c61f0e3813b26e4f719ecc641b70c9762b6f9d1c', 'dist/LIB9511.LIB': '544fff11c2a709897e2b66ac9abb9d4509f386260b5a213a10975de147cc3050', 'dist/LIBC.LIB': '2c8d9c82e8d80092d0c4abe3e53c324c27cba3e0ec3f82fdcecccc68247ad4ee', 'dist/LIBCORIG.LIB': 'f5c1858b11cda267bb3224cf2faa056d4dcda751b5519332ce60a2dd00c3084f', 'dist/LIBF.LIB': '43c9b8e687afec961f8ae4d3668d6c8e0a8beae83f721589abb1a57c43caf188', 'dist/LIBFORIG.LIB': 'f33a0d85f8dfde9571ae5506cd4954ea3c68d7096896e76c62868eb16475fdd1', 'dist/LIBOVR.LIB': '1e4dfb58f87e0f5753227c6368b8fd99dc0ef1966ff5ef70edc8b2a4592e7f49', 'dist/LIBR.COM': 'aef1a8b76a5baf9b51c461ad04c0c59be8f9a5b191685d3652037a6da4023a7d', 'dist/LIMITS.H': 'a76dda9ab7bf8bacb846e0e2ab2ff9c804d003f55424fdeeb47c58178d9dc761', 'dist/LINQ.COM': 'a36c604f480977bf8001a6bab2c2571072fac0fa01d905ce98f72840fd79ab65', 'dist/MATH.H': 'f32728465fc4e1f1bb028b234a5fe51a38bfdf9ccd8a1c3a145d38eb5e0e22af', 'dist/NRTCPM.OBJ': '8e4837d65ec7d84ea87685cdf16a5e297e4c6f6583d003766543e736f4e78275', 'dist/OBJTOHEX.COM': '9b8bfe0ed6c947999fe61253b273614279e5afabbce644d0c6b02c752b2cb7fc', 'dist/OPTIM.COM': '833645161461db9d938e13683ec773be4d9590f238d08e458999950adc78576e', 'dist/OPTIONS': 'dd085dd4a7303d60ec4c94d8d7d91b1471bf16b4ff8e72e4823a7feb2f8330e5', 'dist/OVERLAY.H': 'be537c2eea1f897eaff620002c6af26208882149ef7b8673de1ba52c185cae16', 'dist/P1.COM': 'b54312b3547945781b0582b20ecb676b01742cbbaef2f9b0561d1419cf14b8b8', 'dist/RRTCPM.OBJ': '3cd8b33870922053d0082fe7cac16fba2eea7e3992ed91a2902aeee4a7eab58d', 'dist/SETJMP.H': '08550e9dca6d417de202699aa6a1f1c1fa3fb2633ae99278a1f8330e3f0bcab2', 'dist/SIGNAL.H': '2482464423194b5e3ae824f9e84da28690162205101cace3162ebc7ce827bea9', 'dist/STAT.H': 'edbe1b5eb47025136984f70460f8fc0bca94b99345d7d7fb2fe1d84a3de408c4', 'dist/STDARG.H': '0db2d027d94f47f15eb8fb0f9a896323aaee8bfeca6bc9c907e0d76dc1103823', 'dist/STDDEF.H': 'f567273ca926d3476acd2a03be3be3bbdeefbbe12a6cd21d7e8c1d700b3cbc1c', 'dist/STDINT.H': 'a70994870d374a5250f2e3ec24f0991d26c230ddc782bd27dd71e890761652f0', 'dist/STDIO.H': '2fcbb328012a17b8ddf3d241b062a19914902db8b2571361c0cf52ceb5b5a8b7', 'dist/STDLIB.H': '19f2e91b29fcc96952abcd3a46ea6a46143575bca7e5607502c64660adf80959', 'dist/STRING.H': '87fef7478a76d065a645c8dca01c5cb2b85536eb048f4f1d62f64e55d3e9260a', 'dist/SYMTOAS.COM': '85d8437c0d37da51d4c29563c4e38514c2f7923c22d692751aa4c95e827f9568', 'dist/SYS.H': 'b6016064fb1d819f3d2a758437a5abdb882a8bfcc70be0c8d18978b2b9f980a1', 'dist/TIME.H': '0f930ba9e17386fa4f6cfbe3590e06afe81c1be62542199b3f8e7f8461e4c341', 'dist/UNIXIO.H': '0b2d416b530c9619732df919e2709ddd49b60def9240d4bf7df508e7183f36a3', 'dist/ZAS.COM': 'fa0a6ababf05d9320ca01d6ca4797bca49168e0c8b38c96c0f33ec80f6a62585', 'LICENSE': '3ac13b8f34faf96dc324d78d8df31a40c298874477285a08168d551f72f6afbf'}
HITECH_CRLF = ['LICENSE', 'dist/AM9511.H', 'dist/ASSERT.H', 'dist/CONIO.H', 'dist/CPM.H', 'dist/CTYPE.H', 'dist/EXEC.H', 'dist/FLOAT.H', 'dist/HITECH.H', 'dist/LIMITS.H', 'dist/MATH.H', 'dist/OPTIONS', 'dist/OVERLAY.H', 'dist/SETJMP.H', 'dist/SIGNAL.H', 'dist/STAT.H', 'dist/STDARG.H', 'dist/STDDEF.H', 'dist/STDINT.H', 'dist/STDIO.H', 'dist/STDLIB.H', 'dist/STRING.H', 'dist/SYS.H', 'dist/TIME.H', 'dist/UNIXIO.H']
BBC_COMMIT = '1e932b5ad88e13edda54c785d0ce26ff6fa42089'
BBC_FILES = {'bin/cpm/BBCBASIC.COM': 'ce7209f7e3bc0bde86eadc760e8e838a141a77377d7dbffe90d78dcc1b8acc47', 'licence.txt': 'cc8e92d92cf12fb1d04ddae0b573367f14188df5fcd6c7909d36486ff53a108a', 'tests/ALLTESTS.BBC': '4ab335fadfb18980ee7317bd64b375d704786e1aa40172bcf5d055244fff728d', 'tests/ARRAYTST.BBC': '98b9c14ef4dd0abf93d690f0d29c60d7f7b94289d98d3b0c04b28c18ccf1e7b0', 'tests/BYREFTST.BBC': '223d7962e176785eafe6d84acfcc9544a6aac1c23ed6fe17d27f6d0751881dc6', 'tests/ERRORTST.BBC': 'b776bf91f9c24bf903b1e6f9d3ff5bbd497c70da79e8456b0c3a2c3168a1aa4f', 'tests/EXITTEST.BBC': 'b1be8c5708efc8ff7451c664bd84a453ac30e07dae8bd4f0572e22e40f1be8b1', 'tests/FILETEST.BBC': '2f81d984dc2d055c56f93d07c898d64da5b4629ab261cbc0c98b1681eb84b09a', 'tests/FORTEST.BBC': '581ba478f76aa3ab39995670fa752d881a5666eabc6dc0bdf7fb475b0a1fce1b', 'tests/INT32TST.BBC': '9db2a2eb9e90812b7f689046c3c13a101e6934c0a22d790a269ed00b2ddd1490', 'tests/SLICETST.BBC': '0f9bb74d84e67f8191586d6b9fde0a8b6dd97bdaac52cd5e5c79d932df0400bd'}
SOURCES = {
    'hitech': ('https://raw.githubusercontent.com/agn453/HI-TECH-Z80-C/' + HITECH_COMMIT + '/', HITECH_FILES),
    'bbcbasic': ('https://raw.githubusercontent.com/rtrussell/BBCZ80/' + BBC_COMMIT + '/', BBC_FILES),
}


def fetch(source):
    """{path in its repository: bytes}, each checked against its pin (and, for HI-TECH C, with the CRLF line ends
    a checkout gives the text files, as CP/M wants them)."""
    base, files = SOURCES[source]
    out = {}
    for rel, want in files.items():
        cached = CACHE / source / rel
        data = cached.read_bytes() if cached.exists() else None
        if data is None or hashlib.sha256(data).hexdigest() != want:
            try:
                with urllib.request.urlopen(base + rel, timeout=30) as r:
                    data = r.read()
            except OSError as e:
                raise Unavailable(f'{source}: {rel} could not be fetched ({e})') from None
            if hashlib.sha256(data).hexdigest() != want:
                raise Unavailable(f'{source}: {rel} is not the file pinned at {base}')
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(data)
        if source == 'hitech' and rel in HITECH_CRLF:
            data = data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        out[rel] = data
    return out


def hitech():
    out = {}
    for rel, data in fetch('hitech').items():
        name = rel.split('/')[-1].upper()
        if not rel.startswith('dist/') or name in ('C-ORIG.COM', 'C309.COM'):
            continue
        out['C.COM' if name == 'C309-21.COM' else name] = data
    return out


def bbcbasic():
    return {rel.split('/')[-1].upper(): data for rel, data in fetch('bbcbasic').items() if not rel.endswith('.txt')}


def licences():
    return {'HITECH.TXT': fetch('hitech')['LICENSE'].decode('latin-1'),
            'BBCBASIC.TXT': fetch('bbcbasic')['licence.txt'].decode('latin-1').replace('\r\n', '\n').replace('\n', '\r\n')}
