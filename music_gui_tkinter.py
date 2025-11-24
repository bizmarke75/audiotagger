import threading
import queue
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from music_library_manager import fix_library


def worker(folder: str, q: queue.Queue, workers: int = 1, exclude: list = None):
    def progress_cb(done, total):
        q.put(('progress', (done, total)))

    def output_cb(msg):
        q.put(('output', msg))

    try:
        fix_library(folder, organize=True, progress_callback=progress_cb, output_callback=output_cb, workers=workers, exclude=exclude)
    except Exception as e:
        q.put(('output', f'Worker error: {e}'))
    q.put(('done', True))


def start_process(folder_var: tk.StringVar, workers_var: tk.StringVar, exclude_var: tk.StringVar, progress_var: tk.IntVar, log_widget: scrolledtext.ScrolledText, btn: tk.Button, q: queue.Queue):
    if not folder_var.get():
        messagebox.showerror("Error", "Please select a music folder.")
        return
    log_widget.delete('1.0', tk.END)
    # parse workers and exclude
    try:
        workers = int(workers_var.get() or 1)
    except Exception:
        workers = 1
    exclude_raw = exclude_var.get() or ''
    exclude = [s.strip() for s in exclude_raw.split(',') if s.strip()]
    log_widget.insert(tk.END, f"Scanning {folder_var.get()}... (workers={workers}, exclude={exclude})\n")
    btn.config(state='disabled')
    threading.Thread(target=worker, args=(folder_var.get(), q, workers, exclude), daemon=True).start()


def browse_folder(folder_var: tk.StringVar):
    foldername = filedialog.askdirectory()
    if foldername:
        folder_var.set(foldername)


def poll_queue(root: tk.Tk, q: queue.Queue, progress_var: tk.IntVar, log_widget: scrolledtext.ScrolledText, total_files_estimate=100):
    try:
        while True:
            item = q.get_nowait()
            if item[0] == 'output':
                log_widget.insert(tk.END, item[1] + "\n")
                log_widget.see(tk.END)
            elif item[0] == 'progress':
                done, total = item[1]
                percent = int(done / total * 100) if total else 100
                progress_var.set(percent)
            elif item[0] == 'done':
                log_widget.insert(tk.END, "Done!\n")
                log_widget.see(tk.END)
                # Re-enable start button by searching for it
                for w in root.winfo_children():
                    if isinstance(w, tk.Button) and w['text'] == 'Start':
                        w.config(state='normal')
    except queue.Empty:
        pass
    root.after(100, poll_queue, root, q, progress_var, log_widget)


def main():
    root = tk.Tk()
    root.title("Music Library Deduper (Tkinter)")
    folder_var = tk.StringVar()
    workers_var = tk.StringVar(value='1')
    exclude_var = tk.StringVar(value='')
    progress_var = tk.IntVar()
    q: queue.Queue = queue.Queue()

    tk.Label(root, text="Music Folder:").grid(row=0, column=0, padx=2, pady=2, sticky='e')
    tk.Entry(root, textvariable=folder_var, width=48).grid(row=0, column=1, padx=2, pady=2)
    tk.Button(root, text="Browse", command=lambda: browse_folder(folder_var)).grid(row=0, column=2, padx=2, pady=2)
    tk.Label(root, text="Workers:").grid(row=1, column=0, padx=2, pady=2, sticky='e')
    tk.Entry(root, textvariable=workers_var, width=6).grid(row=1, column=1, padx=2, pady=2, sticky='w')
    tk.Label(root, text="Exclude (comma-separated):").grid(row=1, column=1, padx=70, pady=2, sticky='w')
    tk.Entry(root, textvariable=exclude_var, width=30).grid(row=1, column=1, padx=220, pady=2, sticky='w')

    prog_bar = tk.Scale(root, variable=progress_var, from_=0, to=100, orient='horizontal', length=400)
    prog_bar.grid(row=1, column=0, columnspan=3, padx=6, pady=4)

    log_widget = scrolledtext.ScrolledText(root, width=88, height=20)
    log_widget.grid(row=2, column=0, columnspan=3, padx=4, pady=6)

    start_btn = tk.Button(root, text="Start", width=12, command=lambda: start_process(folder_var, workers_var, exclude_var, progress_var, log_widget, start_btn, q))
    start_btn.grid(row=3, column=0, columnspan=3, pady=8)

    root.after(100, poll_queue, root, q, progress_var, log_widget)
    root.mainloop()


if __name__ == '__main__':
    main()
