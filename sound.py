"""Sound effects for Pacboy.

Loads the .wav files in ./sfx and exposes a tiny play() API. Everything fails
soft: if there's no audio device (e.g. a headless machine) the game still runs,
just silently.
"""

import os

import pygame

# event name -> filename in sfx/
_SOUND_FILES = {
    "start": "beginning.wav",      # a run begins
    "chomp": "chomp.wav",          # coin eaten
    "cherry": "eatfruit.wav",      # cherry (power-up) eaten
    "ghost": "eatghost.wav",       # frightened enemy eaten
    "death": "death.wav",          # life lost / game over
    "level": "intermission.wav",   # level cleared
    "next": "extrapac.wav",        # advancing to the next level
}

_SFX_DIR = os.path.join(os.path.dirname(__file__), "sfx")

_sounds = {}          # event name -> pygame.mixer.Sound
_chomp_channel = None  # dedicated channel so rapid coin chomps don't pile up
_enabled = False


def init():
    """Initialise the mixer and load every sound. Safe to call once at startup."""
    global _enabled, _chomp_channel
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
    except pygame.error:
        _enabled = False
        return
    for name, filename in _SOUND_FILES.items():
        path = os.path.join(_SFX_DIR, filename)
        try:
            _sounds[name] = pygame.mixer.Sound(path)
        except (pygame.error, FileNotFoundError):
            pass
    _chomp_channel = pygame.mixer.Channel(0)
    _enabled = True


def play(name):
    """Play a sound by event name; no-op if audio is unavailable."""
    if not _enabled:
        return
    sound = _sounds.get(name)
    if sound is None:
        return
    if name == "chomp":
        # Restart on a reserved channel so the waka-waka doesn't stack up.
        _chomp_channel.play(sound)
    else:
        sound.play()
