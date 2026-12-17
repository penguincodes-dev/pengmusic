
# DONT WORRY THERE WILL BE DOCUMENTATION 
# At some point


# TO DO:
# 1. Link the playback state 

from PySide6.QtWidgets import (
    QWidget,
    QApplication,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QProgressBar,
    QSlider
)

from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtCore import QUrl, Qt, QTimer, QSignalBlocker

import subprocess, os, random

from mutagen import File


# DATABASE

import sqlite3
connection = sqlite3.connect("penguin_music.db")

# Cursor - executes SQL statements and retrieves their results 
cursor = connection.cursor()

# Creating the main database with songs
cursor.execute("""
    CREATE TABLE IF NOT EXISTS songs (
        id INTEGER PRIMARY KEY,
        title TEXT,
        file_path TEXT
    )
""")


# id INTEGER     - creates the column for IDs
# title TEXT     - creates the column for music names
# file_path TEXT - creates the column for music paths


# Creating the playback_state database with the last song the user closed the app
cursor = connection.cursor()

cursor.execute("""
    CREATE TABLE IF NOT EXISTS playback_state (
        id INTEGER PRIMARY KEY,
        current_song TEXT,
        position INTEGER
    )
""")
# id INTEGER        - creates the column for an ID
# current_song TEXT - creates the column for the text of 
# last song before the app was close
# position INTEGER  - creates the column for the music position in milliseconds 

cursor.execute("""
    INSERT OR IGNORE INTO playback_state
    (id, current_song, position)
    VALUES (1, '', 0)
""")
#  Creating a default playback state if one doesn't exist



def load_playback_state(media):
    cursor.execute("""
        SELECT current_song, position
        FROM playback_state
        WHERE id = 1
""")

    song = cursor.fetchone() # fetches only one row

    if song is None or not os.path.exists(song[0]):
        return

    position = song[1]
    # This function runs when the media loading status changes
    def restore_position(status): 
        # Wait until Qt has successfully loaded the media file
        if status == QMediaPlayer.MediaStatus.LoadedMedia:
            # Restore the previous playback position
            media.setPosition(position)
            # Disconnect the function to avoid unnecessary calls
            media.mediaStatusChanged.disconnect(restore_position)

    media.mediaStatusChanged.connect(restore_position)
    media.setSource(QUrl.fromLocalFile(song[0]))


def clean_music_library():
    cursor.execute("""
        SELECT current_song
        FROM playback_state
        WHERE id = 1
    """)
    playback_song = cursor.fetchone()[0]

    for music in music_library.copy():
        if os.path.exists(music):
            pass
        else:
            cursor.execute("""
            DELETE FROM songs 
            WHERE file_path = ?
            """, (music,))
            music_library.remove(music)
            if music in shuffled_library:
                shuffled_library.remove(music)
            if music == playback_song:
                cursor.execute("""
                    UPDATE playback_state
                    SET current_song = '', position = 0
                    WHERE id = 1
                """)
    connection.commit()



class MusicWindow(QWidget):
    def closeEvent(self, event):
        save_playback_state(self.media)
        event.accept()

    # Creating a class for the music window that inherits QWidget properties
    # Adding closeEvent method so we can save the last song name, 
    # position, file_path etc. 

def save_playback_state(media):
    cursor.execute("""
        UPDATE playback_state
        SET current_song = ?, position = ?
        WHERE id = 1
    """, (
        media.source().toLocalFile(),
        media.position()
    ))
    # updating the playback database with:
    # media file_path of current music
    # media position of current music
    connection.commit()

connection.commit()

def check_music_file(file_path):
    if not os.path.exists(file_path):
        clean_music_library()
        return False

    return True

cursor.execute("SELECT * FROM songs") # Get every song from the database
songs = cursor.fetchall() # Save the songs in a variable
music_library = [song[2] for song in songs] # Save only the file_path

shuffled_library = []

current_index = 0
shuffled_index = 0

# Boolean flag that remembers whether an automatic transition has already been scheduled.
next_scheduled = False
is_shuffled = False

auto_play = True

def toggle_auto_play(auto_play_button, repeat_song_button, timer, media, track_label):
    global auto_play, repeat_song

    auto_play = not auto_play

    if auto_play:
        repeat_song = False

    auto_play_button.setText(
        "Auto-play: ON" if auto_play else "Auto-play: OFF"
    )

    repeat_song_button.setText(
        "Repeat: ON" if repeat_song else "Repeat: OFF"
    )

    if not auto_play:
        timer.stop()
        next_scheduled = False

    elif media.duration() > 0 and media.position() >= media.duration():
        next_music(media, track_label)


repeat_song = False

def toggle_repeat_song(repeat_song_button, auto_play_button, timer):
    global repeat_song, auto_play, next_scheduled

    repeat_song = not repeat_song

    if repeat_song:
        auto_play = False
        timer.stop()
        next_scheduled = False

    repeat_song_button.setText(
        "Repeat: ON" if repeat_song else "Repeat: OFF"
    )

    auto_play_button.setText(
        "Auto-play: ON" if auto_play else "Auto-play: OFF"
    )


def toggle_shuffle(media, track_label):
    global shuffled_index
    global is_shuffled
    global current_index
    is_shuffled = not is_shuffled

    if is_shuffled:
        shuffle_library(media)
        shuffled_index = 0
    else: 
        if not media.source().isEmpty():
            current_music = media.source().toLocalFile()
            current_index = music_library.index(current_music)
        

#  Shuffling library
def shuffle_library(media):  
    global shuffled_library
    if is_shuffled:
        shuffled_library = music_library.copy()
        random.shuffle(shuffled_library)
        if not media.source().isEmpty():
            current_music = media.source().toLocalFile()
            if current_music in shuffled_library:
                current_music_index = shuffled_library.index(current_music)
                shuffled_library.pop(current_music_index)
                shuffled_library.insert(0, current_music)
    return shuffled_library
    

def random_songs(media, track_label):
    # 1. Stop the current song
    # 2. Shuffle the music library
    # 3. Play the first music from the library, Continue
    # 4. Finish the last song shuffle again.
    global shuffled_library

    if not shuffled_library:
        return

    if media.source().isEmpty():
        file_path = shuffled_library[shuffled_index]
        if not check_music_file(file_path):
            return
        song_url = QUrl.fromLocalFile(file_path)
        track_label.setText(get_title(file_path))
        media.setSource(song_url)
        media.play()

    
# Get title func

def get_title(file_path):
    file = File(file_path)

    if file is not None and file.get("TIT2"):
        return str(file.get("TIT2"))
    else: 
        return os.path.splitext(os.path.basename(file_path))[0]


def next_music(media, track_label):
    global current_index 
    global is_shuffled
    global shuffled_index
    global next_scheduled
    global shuffled_library

    if is_shuffled:
        if not shuffled_library:
            return
        if shuffled_index == len(shuffled_library) - 1:
            shuffled_library = shuffle_library(media)
            shuffled_index = 1 if len(shuffled_library) > 1 else 0
        else:
            shuffled_index += 1
            shuffled_index %= len(shuffled_library)

        file_path = shuffled_library[shuffled_index]
        
        if not check_music_file(file_path):
            return
        
        song_url = QUrl.fromLocalFile(file_path)
        track_label.setText(get_title(file_path))
        media.setSource(song_url)
        media.play()

    else:
        if not music_library:
            return
        else:
            current_index += 1
            current_index %= len(music_library)
        file_path = music_library[current_index]
        if not check_music_file(file_path):
            return
        song_url = QUrl.fromLocalFile(file_path)
        track_label.setText(get_title(file_path))
        media.setSource(song_url)
        media.play()
    next_scheduled = False

def previous_music(media, track_label):
    global current_index
    global is_shuffled
    global shuffled_index
    global next_scheduled

    if is_shuffled:
        if not shuffled_library:
            return
        else:
            shuffled_index -= 1
            shuffled_index %= len(shuffled_library)
            file_path = shuffled_library[shuffled_index]
            if not check_music_file(file_path):
                return
            song_url = QUrl.fromLocalFile(file_path)
            track_label.setText(get_title(file_path))
            media.setSource(song_url)
            media.play()

    else:
        if not music_library:
            return
        current_index -= 1
        current_index %= len(music_library)
        file_path = music_library[current_index]
        if not check_music_file(file_path):
            return
        song_url = QUrl.fromLocalFile(file_path)
        track_label.setText(get_title(file_path))
        media.setSource(song_url)
        media.play()
    next_scheduled = False

# PLAY MUSIC
def play_music(media, track_label):

    # Check whether the library is empty
    if not music_library:
        return


    if media.source().isEmpty():
        # Get the first song from the library
        file_path = music_library[current_index]

        if not check_music_file(file_path):
            return

        # Convert the file path into a Qt URL
        song_url = QUrl.fromLocalFile(file_path)
        track_label.setText(get_title(file_path))
        # Set the selected song as the player's source
        media.setSource(song_url)

    # Start playback
    media.play()

def update_progress(media, slider, track_label, timer):
    global next_scheduled
    global auto_play
    global repeat_song
    song_time_stamp = media.position()
    song_duration = media.duration()
    slider.setRange(0, song_duration)
    slider.setMaximum(song_duration)
    slider.setValue(song_time_stamp)

    if song_time_stamp >= song_duration and song_duration > 0 and not next_scheduled:
        next_scheduled = True
        if repeat_song:
            next_scheduled = False
            media.setPosition(0)
            media.play()

        elif auto_play: 
            timer.start(2000)

def seek_music(media, position):
    media.setPosition(position)

# PAUSE MUSIC
def pause_music(media):
    media.pause()

def seek_volume(volume):
    subprocess.run([
        "wpctl",
        "set-volume",
        "@DEFAULT_AUDIO_SINK@",
        f"{volume}%"
    ])

def get_system_volume():
    result = subprocess.run(
        ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"],
        capture_output=True,
        text=True
    )

    volume = float(result.stdout.split()[1])
    return round(volume * 100)

def sync_system_volume(slider):
    volume = get_system_volume()

    if slider.value() != volume:
        blocker = QSignalBlocker(slider)
        slider.setValue(volume)
        del blocker

# ADD MUSIC
def add_music(playlist_container, media, track_label, playlist_container_label):
    # Open a file dialog and get selected file paths
    file_paths, selected_filter = QFileDialog.getOpenFileNames()

    # Exit if the user selected no files
    if not file_paths:
        return

    # Iterate through the selected files
    for file in file_paths:

        # Skip files already in the library
        if file in music_library:
            continue

        # Add the song into the database
        cursor.execute(
            "INSERT INTO songs (title, file_path) VALUES (?, ?)",
            (get_title(file), file)
        )
        music_library.append(file)
    connection.commit()
    # Display the total number of songs
    music_playlist(playlist_container, media, track_label, playlist_container_label)


def play_certain_music(file_path, media, track_label):
    global current_index
    global shuffled_index
    global next_scheduled

    if not check_music_file(file_path):
        return

    if is_shuffled:
        shuffled_index = shuffled_library.index(file_path)
        next_scheduled = False
    current_index = music_library.index(file_path)
    song_url = QUrl.fromLocalFile(file_path)
    media.setSource(song_url)
    track_label.setText(get_title(file_path))
    media.play()


# Music tracks

def music_playlist(playlist_container, media, track_label, playlist_container_label):
    while playlist_container.layout().count() > 0:
        item = playlist_container.layout().takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()

    playlist_container_label = QLabel("Tracks")
    playlist_container.layout().addWidget(playlist_container_label)
    for music in music_library:
        music_button = QPushButton(f"{get_title(music)}")
        music_button.setProperty("file_path", music)
        file_path = music_button.property("file_path")
        music_button.clicked.connect(lambda checked=False, file_path=file_path: play_certain_music(file_path, media, track_label))
        playlist_container.layout().addWidget(music_button)

# MAIN APPLICATION
def main():
    # Create the Qt application
    app = QApplication([])

    # Create the playback engine and audio output
    media = QMediaPlayer()
    audio = QAudioOutput()

    clean_music_library()

    # Connect the audio output to the player
    media.setAudioOutput(audio)
    load_playback_state(media)
    

    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(
        lambda: next_music(media, track_label)
    )


    # Create the main window and vertical layout
    window = MusicWindow()
    window.media = media
    layout = QVBoxLayout()

    # LABELS
    title_label = QLabel("Penguin Music")
    subtitle_label = QLabel("Free. Open Source. Hyprland + Arch")

    layout.addWidget(title_label)
    layout.addWidget(subtitle_label)

    # track label
    track_label = QLabel("")

    # Music Playlist

    playlist_container = QWidget()
    playlist_container.setLayout(QVBoxLayout())

    playlist_container_label = QLabel("Tracks")
    playlist_container.layout().addWidget(playlist_container_label)

    music_playlist(playlist_container, media, track_label, playlist_container_label)

    layout.addWidget(playlist_container)


    # VOLUME SLIDER

    volume_slider = QSlider(Qt.Orientation.Vertical)
    volume_slider.setRange(0, 100)

    volume_slider.setValue(get_system_volume())

    layout.addWidget(volume_slider)

    volume_slider.valueChanged.connect(seek_volume)

    volume_timer = QTimer()

    volume_timer.timeout.connect(
        lambda: sync_system_volume(volume_slider)
    )

    volume_timer.start(100)

    # TRACK LABEL

    layout.addWidget(track_label)

    # PROGRESS SLIDER

    slider = QSlider(Qt.Orientation.Horizontal)
    layout.addWidget(slider)

    slider.sliderMoved.connect(
        lambda position: seek_music(media, position)
    )

    # progress_bar = QProgressBar()
    # layout.addWidget(progress_bar)

    media.positionChanged.connect(
        lambda position: update_progress(media, slider, track_label, timer)
    )

    # PLAYBACK CONTROLS

    play_previous_button = QPushButton("<")
    play_previous_button.clicked.connect(lambda: previous_music(media, track_label))


    play_button = QPushButton("▶")

    # Pass the media object to the playback function
    play_button.clicked.connect(lambda: play_music(media, track_label))


    play_next_button = QPushButton(">") 
    play_next_button.clicked.connect(lambda: next_music(media, track_label))

    
    pause_button = QPushButton("⏸")
    pause_button.clicked.connect(lambda: pause_music(media))

    repeat_song_button = QPushButton("Repeat: OFF")
    repeat_song_button.clicked.connect(
        lambda: toggle_repeat_song(
            repeat_song_button, auto_play_button, timer
        )
    )


    auto_play_button = QPushButton("Auto-play: ON")
    auto_play_button.clicked.connect(
        lambda: toggle_auto_play(
            auto_play_button, repeat_song_button, timer, media, track_label
        )
    )


    shuffle_button = QPushButton("⇄")
    shuffle_button.clicked.connect(
        lambda checked=False: toggle_shuffle(media, track_label)
    )
    
    layout.addWidget(play_previous_button)
    layout.addWidget(play_button)
    layout.addWidget(play_next_button)

    layout.addWidget(pause_button)
    layout.addWidget(repeat_song_button)
    layout.addWidget(auto_play_button)
    layout.addWidget(shuffle_button)

    # ADD MUSIC BUTTON
    add_music_button = QPushButton("+ Add music")
    add_music_button.clicked.connect(
        lambda: add_music(playlist_container, media, track_label,playlist_container_label)
    )

    layout.addWidget(add_music_button)

    # CONFIGURE THE WINDOW
    window.setWindowTitle("Penguin Music")
    window.setLayout(layout)

    # Display the window
    window.show()

    # Start the Qt event loop
    app.exec()

# This creates window type based on QWidget


# Run main() only when this file is executed directly
if __name__ == "__main__":
    main()
