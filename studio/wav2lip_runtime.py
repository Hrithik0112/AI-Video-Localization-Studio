"""Run the upstream Wav2Lip CLI in its optional environment."""

import runpy
import sys
from pathlib import Path


def main() -> None:
    import librosa.filters
    import torch

    upstream = Path(sys.argv[1])
    sys.path.insert(0, str(upstream.parent))
    sys.argv = [str(upstream), *sys.argv[2:]]
    torch.set_num_threads(4)

    # Upstream predates the keyword-only librosa mel filter signature.
    mel_filter = librosa.filters.mel

    def compatible_mel(sr, n_fft, **kwargs):
        return mel_filter(sr=sr, n_fft=n_fft, **kwargs)

    librosa.filters.mel = compatible_mel
    runpy.run_path(str(upstream), run_name="__main__")


if __name__ == "__main__":
    main()
