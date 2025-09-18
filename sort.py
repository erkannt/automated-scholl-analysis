import argparse
import os
import shutil

from kivy.app import App
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.label import Label


class ImageSorterApp(App):
    def __init__(self, input_folder, output_base, **kwargs):
        super().__init__(**kwargs)
        self.input_folder = input_folder
        self.output_base = output_base
        self.files = [
            f
            for f in os.listdir(input_folder)
            if f.lower().endswith(".png")
            and os.path.isfile(os.path.join(input_folder, f))
        ]
        self.index = 0
        for folder in ["y", "n", "o"]:
            os.makedirs(os.path.join(self.output_base, folder), exist_ok=True)

    def build(self):
        self.layout = BoxLayout(orientation="vertical")
        self.img_widget = Image()
        self.info_label = Label(font_size=20, size_hint_y=0.2)
        self.layout.add_widget(self.img_widget)
        self.layout.add_widget(self.info_label)
        Window.bind(on_key_down=self.on_key)
        self.show_image()
        return self.layout

    def show_image(self):
        if self.index >= len(self.files):
            self.info_label.text = "All images sorted!"
            self.img_widget.source = ""
            return
        file_name = self.files[self.index]
        file_path = os.path.join(self.input_folder, file_name)
        self.img_widget.source = file_path
        self.img_widget.reload()
        self.info_label.text = (
            f"{file_name} ({self.index+1}/{len(self.files)})\nPress y/n/o to sort."
        )

    def on_key(self, window, key, scancode, codepoint, modifier):
        if codepoint and codepoint.lower() in ["y", "n", "o"]:
            file_name = self.files[self.index]
            src = os.path.join(self.input_folder, file_name)
            dst = os.path.join(self.output_base, codepoint.lower(), file_name)
            shutil.move(src, dst)
            print(f"Moved {file_name} to folder '{codepoint.lower()}'.")
            self.index += 1
            self.show_image()


def main():
    parser = argparse.ArgumentParser(description="Sort images into folders.")
    parser.add_argument(
        "input_folder", type=str, help="Path to the folder containing images to sort."
    )
    args = parser.parse_args()

    input_folder = args.input_folder
    output_base = os.path.join(input_folder, "..", "sorted")
    ImageSorterApp(input_folder, output_base).run()


if __name__ == "__main__":
    main()
