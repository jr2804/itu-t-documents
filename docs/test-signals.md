---
title: The test signals
---

The ITU-T publishes **test signals** — speech, images, videos and vectors —
that its recommendations test with, in the **Test Signal Database** of its
*myworkspace* application (`https://www.itu.int/myworkspace`). The package
reads the JSON interface behind it. Everything there is public: listing and
downloading need no TIES account.

## What a test signal is

A test signal belongs to a recommendation or a supplement and holds the
**files** the recommendation tests with. The database holds 43 signals with
176 files at the time of writing. Every signal has a category and a scope:

| Category | What it holds |
|----------|---------------|
| `Voice and audio` | the speech signals of P.501, the coded-speech database of P Suppl. 23, the test vectors of the speech codecs G.711 to G.729.1 |
| `Still Image` | the standardized digitized image set of T.24, the conformance data of JPEG (T.83), JPEG 2000 (T.803) and JPEG XR (T.834), the JPEG AI data of T.840.3 |
| `Video` | the conformance streams of H.264.1, H.265.1 and H.266.1 |
| `Other` | the network model of G.1050 and the interoperability guidelines of H.810 |

The scope is the label of the ITU: the signals of general use — P.50, P.501,
T.24 — are `General`; the files that test one recommendation — the signals
of G.722.2 — are `Recommendation`.

A file is an **archive** — a zip file, a tar ball or a bundle of split 7z
parts — with a status of `In force` or `Superseded`, a version and a
revision. A corrigendum of the recommendation publishes a new revision of a
version; the files that it replaces stay listed as `Superseded`. The size in
the listing is the one the ITU announces, in decimal units: `94.64 MB` is
94 640 000 bytes.

## Addressing a test signal

A signal is addressed by its `ts_id`, the number of the database, or by the
name of its recommendation:

| Written | It means |
|---------|----------|
| `17` | the signal with the `ts_id` 17 |
| `P.501`, `p501`, `ITU-T P.501` | the signal of the recommendation P.501 |
| `P Suppl. 23` | the signal of the supplement 23 of the series P |

The `ts_id` values are the numbers of the ITU and are not consecutive. A name
is matched without its `ITU-T` prefix and without dots and spaces, so `P.501`
and `p 501` are the same signal.

## The listing

```bash
itu-t-documents test-signals
```

<pre><code> 14  P.50             Voice and audio  Artificial voices
 34  P.381            Voice and audio  Technical requirements and test methods for analogue wired headsets or headphones and corresponding universal interface of terminals
 17  P.501            Voice and audio  Test signals for use in telephony and other speech-based applications
</code></pre>

The columns are the `ts_id`, the recommendation, the category and the title.
`--category` narrows the listing to one category:

```bash
itu-t-documents test-signals --category Video
```

<pre><code> 16  H Suppl. 1       Video            Application profile – Sign language and lip-reading real-time conversation using low bit rate video communication
  5  H.264.1          Video            Conformance specification for ITU-T H.264 advanced video coding
 36  H.265.1          Video            Conformance specification for ITU-T H.265 high efficiency video coding
 37  H.266.1          Video            Conformance specification for ITU-T H.266 versatile video coding
 33  J.341            Video            Objective perceptual multimedia video quality measurement of HDTV for digital cable television in the presence of a full reference
</code></pre>

The listing is read from the ITU once and answered from the metadata store
afterwards; `--refresh` reads it again.

## The files

```bash
itu-t-documents test-signal P.501
```

```text
P.501 — Test signals for use in telephony and other speech-based applications
  ts_id 17, Voice and audio, General scope
*  0  Speech_Signals_AnnexB.zip  In force  94640000 bytes
      Speech and Noise Signals Clause B
*  1  Speech_Signals_AnnexC.zip  In force  29660000 bytes
      Speech Signals Clause C
*  2  Speech_Signals_AnnexD.zip  In force  6500000 bytes
      Speech Signals Clause D
*  3  Speech_Signals_AnnexE.zip  In force  417810 bytes
      Speech Signals Clause E
*  4  Test_Signals_Clause_7.zip  In force  28550000 bytes
      Test Signals Clause 7
   5  Speech_Signals_AnnexB.zip  Superseded  94700000 bytes
      Speech and Noise Signals Clause B
   6  Speech_Signals_AnnexC.zip  Superseded  29880000 bytes
      Speech Signals Clause C
   7  Speech_Signals_AnnexD.zip  Superseded  6480000 bytes
      Speech Signals Clause D
   8  Speech_Signals_AnnexE.zip  Superseded  417740 bytes
      Speech Signals Clause E
   9  Test_Signals_Clause_7.zip  Superseded  29150000 bytes
      Test Signals Clause 7
  10  Speech_and_Noise_Signals_Clause_B.zip  Superseded  94620000 bytes
      Speech and Noise Signals Clause B
  11  Speech_Signals_Clause_C.zip  Superseded  29620000 bytes
      Speech Signals Clause C
  12  Speech_Signals_Clause_D.zip  Superseded  5940000 bytes
      Speech Signals Clause D
  13  Test_Signals_Clause_7.zip  Superseded  28570000 bytes
      Test Signals Clause 7
  * in force. Download a file by its position or its name.
```

The files in force come first, then the superseded ones from the newest
version and revision to the oldest. The `*` marks a file in force. The
**position** of a file is its number in that list, and the position is the
better address: a superseded file often keeps the name of the one in force —
`Speech_Signals_AnnexB.zip` is at the positions `0` and `5`. A name resolves
to the first file that carries it, the one in force.

`test-signal-files` prints the same list without the description of every
file:

```bash
itu-t-documents test-signal-files P.501
```

The files of a signal are read from the ITU once per signal and kept;
`--refresh` reads them again.

## The download

=== "Command line"

    ```bash
    itu-t-documents download-test-signal P.501 3
    itu-t-documents download-test-signal P.501 Speech_Signals_AnnexE.zip
    ```

    ```text
    /home/you/.cache/itu-t-documents/files/test-signals/17/17114/Speech_Signals_AnnexE/
      AnnexE/P501_E_EN_mf_FB_48k.wav (624044 bytes)
      Readme.txt (2561 bytes)
    ```

=== "Python"

    ```python
    from itu_t_documents import ItuDocuments

    with ItuDocuments() as api:
        file, path = api.download_test_signal("P.501", 3)
        file.name, path
        # ('Speech_Signals_AnnexE.zip', PosixPath('.../files/test-signals/17/17114/Speech_Signals_AnnexE'))
    ```

=== "MCP"

    ```json
    {
      "address": "P.501",
      "file": 3
    }
    ```

    ```json
    {
      "name": "Speech_Signals_AnnexE.zip",
      "path": "/home/you/.cache/itu-t-documents/files/test-signals/17/17114/Speech_Signals_AnnexE",
      "unpacked": true
    }
    ```

The command prints the directory the archive was unpacked into and the files
it holds, with their size on disk. The archive itself stays next to the
directory. A file is downloaded once and answered from the cache afterwards.

Several files are several gigabytes. A download is streamed to a `.part`
file, checked and renamed; a download that fails or is interrupted leaves
nothing behind.

The options of the command:

| Option | Meaning | Default |
|--------|---------|---------|
| `ADDRESS` | The `ts_id` or the name of the recommendation, as the first positional argument | required |
| `FILE` | The position of the file in the listing, or its name, as the second positional argument | required |
| `--output-file`, `-o` | A path to deliver the archive, or the unpacked directory, to | the file cache |
| `--refresh` | Read the listing of the files again from the ITU | off |
| `--depth` | How many levels of archives are unpacked: `0` keeps the archive | the depth of the configuration, `1` |

With `--depth 0` the archive is kept as it is:

```bash
itu-t-documents download-test-signal P.501 Speech_Signals_AnnexE.zip --depth 0
```

```text
/home/you/.cache/itu-t-documents/files/test-signals/17/17114/Speech_Signals_AnnexE.zip (427835 bytes)
```

The size a download prints is the size of the file on disk, which can differ
from the size the ITU announces in the listing.

### The archives

A zip file and a tar ball are **unpacked**, and the files they hold are the
signal. The unpacking follows `[general] extract_depth` like the
[publications](publications.md#the-archives): `1` unpacks the archive, `2`
unpacks an archive that it holds, `0` keeps it.

A bundle of split 7z parts is **not** unpacked. The ITU publishes it as one
file per part — `jpegai_train-natural-cropped_00000-01299_bundle.7z.001`,
`.002`, … up to `.009` — and every part is a file of the listing with its own
position; download every part to have the bundle, and unpack it with a tool
of your own.

The bytes of an answer are checked before they are stored. A zip file has to
begin like a zip file, a tar ball like a tar ball and the first part of a 7z
bundle like a 7z archive. When the ITU answers with a page instead — its
access policy, most likely — the command fails with
`InvalidDocumentError` rather than storing the page as the file. A link that
publishes no file — the ITU answers `404` — fails with `FileNotFoundError`,
and the message names the file and the link: `… is not published at …`.

### The cache

A file is cached under its signal and its record, next to the directory it
was unpacked into:

```text
~/.cache/itu-t-documents/files/test-signals/17/17114/
├── Speech_Signals_AnnexE/
│   ├── AnnexE/
│   │   └── P501_E_EN_mf_FB_48k.wav
│   └── Readme.txt
└── Speech_Signals_AnnexE.zip
```

The directory has the name of the archive without its suffix. The record is
the edition the file belongs to — `17114` is `P.501 (07/2026)` — and a
superseded edition has its own record, so it never overwrites the files in
force.

## The Python API

The methods of `ItuDocuments`:

```python
test_signals(*, refresh=False, category: SignalCategory | None = None) -> list[TestSignal]
test_signal(address: str, *, refresh=False) -> TestSignal
test_signal_files(address: str, *, refresh=False) -> list[SignalFile]
download_test_signal(address: str, file: int | str, *, output_file=None, refresh=False, depth=None) -> tuple[SignalFile, Path]
```

`test_signal` returns one signal, `test_signal_files` its files in the order
of the listing, and `download_test_signal` the file it chose together with
the path of the download — the archive, or the directory it was unpacked
into. `file` is the position as an `int` or the name as a `str`; `depth`
overrides the depth of the configuration for that download.

The models are `TestSignal` and `SignalFile` of
`itu_t_documents.models.test_signals`; the enums are `SignalCategory`,
`SignalScope` and `SignalArchiveKind`. See
[the Python API](python-api.md#the-test-signals).

An address that names no signal raises `UnknownEntityError`; the download
raises `InvalidDocumentError` and `FileNotFoundError` as the command does.

## The MCP server

| Tool | Answers |
|------|---------|
| `test_signals` | *"Which test signals does the ITU-T publish for video?"* |
| `test_signal_files` | *"Which files belong to P.501, and which of them are in force?"* |
| `download_test_signal` | *"Download the speech signals of Annex E of P.501."* |

`test_signals` takes a `category` and a `refresh` flag, `test_signal_files`
an `address` and `refresh`, and `download_test_signal` an `address`, the
`file` — a position as a number or a name as a text — and a `depth`. There
is no tool for one signal on its own: the listing covers it, and
`test_signal_files` refuses an address that names no signal. The download
tool has no `output_file`: it returns the path in the cache.

## What the package does not do

- It does not unpack a 7z bundle. The parts are downloaded one by one and
  kept as the ITU publishes them.
- It does not download the recommendation a signal belongs to: `recommendation`
  lists its editions and `download-recommendation` downloads one — see
  [the publications](publications.md).
- It does not judge a signal: it reports what the database of the ITU says
  about it.
