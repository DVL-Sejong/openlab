#!/bin/sh
# Fetches the four released detectors at the commits used in the paper and prepares one environment for each.
#   sh baselines/setup.sh            PYTHON=python3.10 by default
set -e
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3.10}"
mkdir -p external envs

fetch() {
    [ -d "external/$1" ] || git clone "$2" "external/$1"
    git -C "external/$1" checkout -q "$3"
}
fetch gazenet https://github.com/r-zemblys/gazeNet.git 22749999fbffc8243ea02b89e6e26abe358ce021
fetch uneye https://github.com/berenslab/uneye.git f97ca885dd6786cbb2ee8a564e42d781f5f453b9
fetch deep_em_classifier https://github.com/MikhailStartsev/deep_em_classifier.git 9a345a37aab47ac6780ce0d4b5798cc15291c75b
fetch sp_tool https://github.com/MikhailStartsev/sp_tool.git 1a38844421bd892fca9b9a7a2021e27bb0df6bb7

# gazeNet and sp_tool are Python 2 code
if [ ! -f external/.ported ]; then
    "$PYTHON" -m lib2to3 -w -n external/gazenet external/sp_tool > /dev/null
    sed -i.bak 's|padding = map(lambda x: x/2, kernel_size)|padding = [x//2 for x in kernel_size]|; s|padding = \[x/2 for x in kernel_size\]|padding = [x//2 for x in kernel_size]|; s|feat_dim = feat_dim/stride\[0\]+1|feat_dim = feat_dim//stride[0]+1|' external/gazenet/model.py
    rm -f external/gazenet/model.py.bak
    touch external/.ported
fi

for name in remodnav uneye gazenet cnn_blstm; do
    [ -d "envs/$name" ] || "$PYTHON" -m venv "envs/$name"
    "envs/$name/bin/pip" install -q -r "requirements/$name.txt"
done
echo "done"
