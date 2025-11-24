import threading
import PySimpleGUI as sg
from music_library_manager import fix_library


def run_worker(folder: str, window: sg.Window, workers: int = 1, exclude: list = None):
    def progress_cb(done, total):
        window.write_event_value('-PROG-', (done, total))

    def output_cb(msg):
        window.write_event_value('-OUTPUT-', msg)

    try:
        fix_library(folder, organize=True, progress_callback=progress_cb, output_callback=output_cb, workers=workers, exclude=exclude)
    except Exception as e:
        window.write_event_value('-OUTPUT-', f'Worker error: {e}')
    window.write_event_value('-DONE-', True)


def main():
    layout = [
        [sg.Text("Music Folder:"), sg.Input(key='FOLDER', size=(50, 1)), sg.FolderBrowse()],
        [sg.Text('Workers:'), sg.Input(default_text='1', size=(6,1), key='WORKERS'), sg.Text('Exclude (comma-separated):'), sg.Input(size=(30,1), key='EXCLUDE')],
        [sg.Button("Start", key='Start'), sg.Button('Exit')],
        [sg.ProgressBar(max_value=100, orientation='h', size=(60, 20), key='PROG')],
        [sg.Multiline(size=(88, 20), key="ML", autoscroll=True, reroute_stdout=False, disabled=False)],
    ]

    window = sg.Window("Music Library Deduper (PySimpleGUI)", layout, finalize=True)

    worker_thread = None

    while True:
        event, values = window.read(timeout=100)
        if event in (sg.WIN_CLOSED, 'Exit'):
            break
        if event == 'Start':
            folder = values['FOLDER']
            window['ML'].update('')
            if not folder:
                sg.popup_error('Please select a music folder.')
                continue
            # parse workers and exclude
            try:
                workers = int(values.get('WORKERS') or 1)
            except Exception:
                workers = 1
            exclude_raw = values.get('EXCLUDE') or ''
            exclude = [s.strip() for s in exclude_raw.split(',') if s.strip()]
            window['PROG'].update_bar(0)
            window['ML'].print(f"Scanning {folder}... (workers={workers}, exclude={exclude})")
            worker_thread = threading.Thread(target=run_worker, args=(folder, window, workers, exclude), daemon=True)
            worker_thread.start()

        if event == '-OUTPUT-':
            msg = values[event]
            window['ML'].print(msg)

        if event == '-PROG-':
            done, total = values[event]
            percent = int(done / total * 100) if total else 100
            window['PROG'].update_bar(percent)

        if event == '-DONE-':
            window['ML'].print('Done!')

    window.close()


if __name__ == '__main__':
    main()
