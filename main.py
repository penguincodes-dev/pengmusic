
# DONT WORRY THERE WILL BE DOCUMENTATION 
# At some point
# Deadline until 28 december

from PySide6.QtWidgets import (
    QWidget,
    QApplication,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QProgressBar,
    QSlider,
    QListWidget
)

from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtCore import QUrl, Qt, QTimer, QSignalBlocker, QSize

from PySide6.QtGui import QIcon, QTransform

import subprocess, os, random

from mutagen import File
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import QPixmap, QPainter, QColor
from PySide6.QtCore import QByteArray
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

# creating the dark mode light mode table
cursor.execute("""
    CREATE TABLE IF NOT EXISTS theme (
    id INTEGER PRIMARY KEY,
    color TEXT
    )
""")

cursor.execute(
    """
    INSERT or IGNORE INTO theme (id, color)
    VALUES (1, "dark")
    """
)

cursor.execute("""
    SELECT color
    FROM theme
    WHERE id = 1
""")

theme = cursor.fetchone()[0]

dark_theme = {
    "background": "#000000",
    "surface": "#121212",
    "text": "#ffffff",
    "accent": "#1dd55e"
}

light_theme = {
    "background": "#f5f5f5",
    "surface": "#ffffff",
    "text": "#000000",
    "accent": "#1DB954"
}
def apply_theme():
    if theme == "dark":
        return dark_theme
    else:
        return light_theme

current_theme = apply_theme()



def colored_icon(path, color):
    with open(path, "r", encoding="utf-8") as file:
        svg_data = file.read()    
    svg_data = svg_data.replace("#000000", color)
    renderer = QSvgRenderer(QByteArray(svg_data.encode("utf-8")))
    pixmap = QPixmap(128, 128)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)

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
    global current_index
    global shuffled_index
    cursor.execute("""
        SELECT current_song
        FROM playback_state
        WHERE id = 1
    """)
    playback_song = cursor.fetchone()[0]

    for music in music_library.copy():
        if os.path.exists(music[2]):
            pass
        else:
            cursor.execute("""
            DELETE FROM songs 
            WHERE file_path = ?
            """, (music,))
            
            # Update normal library index
            removed_index = music_library.index(music)
            music_library.remove(music)

            if removed_index <= current_index:
                current_index -= 1

            if music_library:
                current_index %= len(music_library)
            else:
                current_index = 0

            # Update shuffled library index
            if music in shuffled_library:
                removed_index = shuffled_library.index(music)
                shuffled_library.remove(music)

                if removed_index <= shuffled_index:
                    shuffled_index -= 1

                if shuffled_library:
                    shuffled_index %= len(shuffled_library)
                else:
                    shuffled_index = 0
            else:
                pass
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


class SongWidget(QWidget):
    def __init__(self, song_id, name, playlist_layout):
        super().__init__()
        self.playlist_layout = playlist_layout
        self.name = name

        self.song_id = song_id
        self.song_layout = QHBoxLayout()
        self.setLayout(self.song_layout)

        self.song_label = QLabel(self.name)
        self.song_layout.addWidget(self.song_label)

        self.song_play_pause_button = QPushButton()
        self.song_play_pause_button.setIcon(colored_icon("icons/play_button.svg", current_theme["text"]))
 
        self.song_delete_button = QPushButton("X")
        self.song_delete_button.clicked.connect(self.delete_song)

        self.song_layout.addWidget(self.song_play_pause_button)
        self.song_layout.addWidget(self.song_delete_button)

    def update_play_pause_icon(self, state):
        icon_path = ""
        if state == QMediaPlayer.PlaybackState.PlayingState:
            icon_path = "icons/pause_button.svg"
        elif state == QMediaPlayer.PlaybackState.StoppedState:
            return
        else:
            icon_path = "icons/play_button.svg"
        self.song_play_pause_button.setIcon(colored_icon(icon_path, current_theme["text"]))
    def delete_song(self):
        cursor.execute(
            "DELETE FROM songs WHERE id = ?",
            (self.song_id,)
        )
        connection.commit()
        self.playlist_layout.removeWidget(self)
        self.deleteLater()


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

# Fetch all songs from the database
cursor.execute("SELECT * FROM songs")
music_library = cursor.fetchall()
# Each row is returned as a tuple:
# (id, title, file_path)
# Example:
# (1, "CORALINA (Maneskin)", "/home/songs/CORALINA (Maneskin).mp3")

shuffled_library = []

current_index = 0
shuffled_index = 0

# Boolean flag that remembers whether an automatic transition has already been scheduled.
next_scheduled = False
is_shuffled = False

auto_play = True
repeat_song = False

def toggle_repeat(media, track_label, repeat_song_button, play_pause_button): 
    global auto_play, repeat_song

    repeat_song = repeat_song_button.isChecked()

    if repeat_song:       
        auto_play = False 
    else:
        auto_play = True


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
def add_music(playlist_container, media, track_label):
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
    music_playlist(playlist_container, media, track_label)


def play_certain_music(file_path, media, track_label):
    global current_index, shuffled_index, next_scheduled

    if not check_music_file(file_path):
        return

    if is_shuffled:
        shuffled_index = shuffled_library.index(file_path)
        next_scheduled = False
    current_index = next(
        i for i, music in enumerate(music_library)
        if music[2] == file_path 
    )
    song_url = QUrl.fromLocalFile(file_path)
    media.setSource(song_url)
    track_label.setText(get_title(file_path))
    media.play()
    auto_play = True


# Music tracks

def music_playlist(playlist_container, media, track_label):
    while playlist_container.layout().count() > 0:
        item = playlist_container.layout().takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()

    for music in music_library:
        song_widget = SongWidget(music[0], music[1], playlist_container.layout())
        file_path = music[2]
        song_widget.song_play_pause_button.clicked.connect(
            # we need checked = False because Qt sends False when
            # the button is clicked, and your lambda mistakenly treats 
            # that False as the file path.
            lambda checked=False, path=file_path: play_certain_music(path, media, track_label))
        playlist_container.layout().addWidget(song_widget)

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

    window.setStyleSheet(f"""
        MusicWindow {{
            background-color: {current_theme["background"]};
            margin: 0;
        }}
    """)

    main_content = QHBoxLayout()
    
    player_layout = QVBoxLayout()
    library_layout = QVBoxLayout()

    # ================= 
    #   PLAYER_LAYOUT
    # ================= 
    

    # TRACK LABEL
    track_label = QLabel("")
    track_label.setStyleSheet(f"""
        color: {current_theme["text"]};
        margin-bottom: 0px;
    """)
    player_layout.addWidget(track_label)

    # VOLUME SLIDER
    volume_slider = QSlider(Qt.Orientation.Horizontal)
    volume_slider.setStyleSheet(f"""
        QSlider::groove:horizontal {{
            background-color: {current_theme["surface"]};
            height: 5px;
            border-radius: 2px;
        }}
        QSlider::sub-page {{
            background-color: #b3b3b3;
            height: 5px;
            border-radius: 2px;
        }}
        QSlider::add-page {{
            background-color: {current_theme["surface"]};   
        }}
        QSlider::handle:horizontal {{
            background: {current_theme["text"]};
            border: 1px solid #ffffff;
            width: 10px;
            height: 10px;
            margin: -3px 0;
            border-radius: 5px;
        }}
    """)
    volume_slider.setRange(0, 100)
    volume_slider.setValue(get_system_volume())
    player_layout.addWidget(volume_slider)

    volume_slider.valueChanged.connect(seek_volume)
    volume_timer = QTimer()
    volume_timer.timeout.connect(
        lambda: sync_system_volume(volume_slider))
    volume_timer.start(100)

    # PROGRESS SLIDER
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setStyleSheet(f"""
        QSlider::groove:horizontal {{
            background: {current_theme["surface"]};
            height: 5px;
            border-radius: 2px;
        }}

        QSlider::sub-page:horizontal {{ 
            background: {current_theme["accent"]};
            border-radius: 2px;
        }}

        QSlider::add-page:horizontal {{
            background: {current_theme["surface"]};
            border-radius: 2px;
        }}

        QSlider::handle:horizontal {{
            background: {current_theme["text"]};
            border: 1px solid #ffffff;
            width: 10px;
            height: 10px;
            margin: -3px 0;
            border-radius: 5px;
        }}
    """)

    # groove - slider track
    # sub-page - filled portion
    # add-page - unfilled portion
    # handle -draggable circle

    player_layout.addWidget(slider)

    slider.sliderMoved.connect(
        lambda position: seek_music(media, position))

    media.positionChanged.connect(
        lambda position: update_progress(media, slider, track_label, timer))

    # PLAYBACK CONTROLS
    playback_controls = QWidget()
    playback_controls_layout = QHBoxLayout(playback_controls)
    
    play_previous_button = QPushButton()

    previous_icon = QIcon("icons/next_previous_button.svg")
    play_previous_button.setIcon(colored_icon("icons/next_previous_button.svg", current_theme["text"]))


    play_previous_button.clicked.connect(lambda: previous_music(media, track_label))
 
    play_pause_button = QPushButton()
    play_icon = QIcon("icons/play_button.svg")
    play_pause_button.setIcon(play_icon)
    pause_icon = QIcon("icons/pause_button.svg")
 
    play_pause_button.setIcon(
        colored_icon("icons/play_button.svg", current_theme["text"])
    )
 
    def toggle_play_pause():
        if media.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            pause_music(media)
        else:
            play_music(media, track_label)  

    def update_play_pause_icon(state):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            icon_path = "icons/pause_button.svg"
        elif state == QMediaPlayer.PlaybackState.StoppedState and repeat_song:
            return
        else:
            icon_path = "icons/play_button.svg"
        play_pause_button.setIcon(
            colored_icon(icon_path, current_theme["text"])
            )
    media.playbackStateChanged.connect(update_play_pause_icon)

    play_pause_button.clicked.connect(toggle_play_pause)
    play_next_button = QPushButton()

    icon = colored_icon(
    "icons/next_previous_button.svg",
    current_theme["text"]
    )
    pixmap = icon.pixmap(64, 64).transformed(
        QTransform().scale(-1, 1)
    )

    play_next_button.setIcon(QIcon(pixmap))
    
    play_next_button.clicked.connect(lambda: next_music(media, track_label))
    
    # add buttons to playback_controls_layout

    def update_shuffle_icon(shuffle_button):
        color = current_theme["accent"] if shuffle_button.isChecked() else current_theme["text"]
        shuffle_button.setIcon(
            colored_icon("icons/shuffle_music.svg", color)
        )
    def update_repeat_icon(repeat_song_button):
        color = current_theme["accent"] if repeat_song_button.isChecked() else current_theme["text"]
        repeat_song_button.setIcon(
            colored_icon("icons/repeat_music.svg", color)
        )
    repeat_song_button = QPushButton()
    repeat_icon = QIcon("icons/repeat_music.svg")
    repeat_song_button.setIcon(colored_icon("icons/repeat_music.svg", current_theme["text"]))
    repeat_song_button.setCheckable(True)
    repeat_song_button.clicked.connect(lambda: toggle_repeat(media, track_label, repeat_song_button, play_pause_button))
    repeat_song_button.clicked.connect(lambda: update_repeat_icon(repeat_song_button))

    shuffle_button = QPushButton()
    shuffle_icon = QIcon("icons/shuffle_music.svg")
    shuffle_button.setIcon(colored_icon("icons/shuffle_music.svg", current_theme["text"]))
    shuffle_button.setCheckable(True)
    shuffle_button.clicked.connect(lambda checked=False: toggle_shuffle(media, track_label))
    shuffle_button.clicked.connect(lambda: update_shuffle_icon(shuffle_button))

    playback_controls_layout.addWidget(repeat_song_button)
    playback_controls_layout.addWidget(play_previous_button)
    playback_controls_layout.addWidget(play_pause_button)
    playback_controls_layout.addWidget(play_next_button)
    playback_controls_layout.addWidget(shuffle_button)

    playback_controls.setStyleSheet(f"""
        background-color: {current_theme['surface']};
    """)
    playback_controls.setFixedHeight(60)

    # Buttons styles

    buttons = [repeat_song_button, play_previous_button, play_next_button, shuffle_button]
    for button in buttons:
        button.setIconSize(QSize(22,22))
        button.setFixedSize(40, 40)
        button.setStyleSheet(f"""
        border: none;
        border-radius: 50%;
        background-color: transparent; 
        """)
    play_pause_button.setIconSize(QSize(35,35))
    play_pause_button.setFixedSize(40, 40)
    play_pause_button.setStyleSheet("""
        border: none;
        border-radius: 50%;
        background-color: none;
        """)

    player_layout.addWidget(playback_controls)

    # ================= 
    #  LIBRARY_LAYOUT
    # ================= 

    theme_button = QPushButton()
    # Bc you cant set width inside style sheet use this:
    theme_button.setFixedSize(40, 40)
    theme_button.setStyleSheet(f"""
        border: none;
        border-radius: 20px;
        background-color: {current_theme["surface"]};
    """)
    dark_mode_icon = QIcon("icons/dark_theme.svg")
    theme_button.setIcon(colored_icon("icons/dark_theme.svg", current_theme["text"]))
    light_mode_icon = QIcon("icons/light_theme.svg")

    def toggle_theme():
        global theme, current_theme
        if theme == "dark":
            theme = "light" 
            theme_button.setIcon(colored_icon("icons/light_theme.svg", current_theme["text"]))
        else:
            theme = "dark"
            theme_button.setIcon(colored_icon("icons/dark_theme.svg", current_theme["text"]))
            current_theme = apply_theme()
            cursor.execute("""
            UPDATE theme
            SET color = ?
            WHERE id = 1    
            """,
            (theme, )
            )   
            connection.commit()

    theme_button.setIconSize(QSize(22, 22))
    theme_button.clicked.connect(toggle_theme)
    
    # ADD MUSIC BUTTON
    add_music_button = QPushButton("+ Add music")
    add_music_button.setFixedHeight(40)
    add_music_button.setStyleSheet(f"""
        background-color: {current_theme["accent"]};
        color: {current_theme["text"]};
        border: 1px solid {current_theme["accent"]};
        font-weight: bold;
        border-radius: 5px;
        margin-right: 5px;

    """)
    add_music_button.clicked.connect(
        lambda: add_music(playlist_container, media, track_label)
    )

    library_buttons_layout = QHBoxLayout()
    library_buttons_layout.setContentsMargins(5, 0, 0, 0)
    library_buttons_layout.addWidget(theme_button)
    # To take everything thats left we add , 1
    library_buttons_layout.addWidget(add_music_button, 1)



    # Music Playlist
    playlist_container = QWidget()
    playlist_container.setLayout(QVBoxLayout())

    music_playlist(playlist_container, media, track_label)
    library_layout.addLayout(library_buttons_layout)
    library_layout.addWidget(playlist_container)

    # CONFIGURE THE WINDOW

    window.setWindowTitle("Penguin Music")
    window.setLayout(main_content)
    # For a 50 50 split we add ,1 to the .addLayout
    main_content.addLayout(player_layout, 1)
    main_content.addLayout(library_layout, 1)

    # Display the window
    window.show()

    # Start the Qt event loop
    app.exec()

# This creates window type based on QWidget


# Run main() only when this file is executed directly
if __name__ == "__main__":
    main()
