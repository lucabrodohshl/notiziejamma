#!/bin/bash
# macOS/Linux launcher for News Scraper GUI
# Double-click this file to start the application (after making it executable)

cd "$(dirname "$0")"

# Activate conda environment (try multiple possible locations)
if [ -f "/opt/anaconda3/etc/profile.d/conda.sh" ]; then
    source /opt/anaconda3/etc/profile.d/conda.sh
elif [ -f "$HOME/anaconda3/etc/profile.d/conda.sh" ]; then
    source "$HOME/anaconda3/etc/profile.d/conda.sh"
elif [ -f "$HOME/miniconda3/etc/profile.d/conda.sh" ]; then
    source "$HOME/miniconda3/etc/profile.d/conda.sh"
fi

conda activate baseEnv

echo "Avvio News Scraper GUI..."

# Avvia l'applicazione in foreground
python -c "from inviojammaontuscia.gui import main; main()"

# Chiudi la finestra del terminale quando l'app termina (macOS)
if [[ "$OSTYPE" == "darwin"* ]]; then
    osascript -e 'tell application "Terminal" to close (every window whose name contains ".command")' &>/dev/null
fi

exit 0
