import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import asyncio
import os
from datetime import datetime
from playwright.async_api import async_playwright
from PIL import Image
import time

class WebsiteScreenshotApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Website Screenshot Recorder")
        self.root.geometry("600x500")

        # variables
        self.mode_var = tk.StringVar(value="fullpage")
        self.gif_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="Ready")
        self.is_running = False

        self._init_ui()

    def _init_ui(self):
        # Input Frame
        input_frame = ttk.LabelFrame(self.root, text="Website URLs (one per line)", padding=10)
        input_frame.pack(fill="both", expand=True, padx=10, pady=5)

        self.url_text = scrolledtext.ScrolledText(input_frame, height=10)
        self.url_text.pack(fill="both", expand=True)

        # Options Frame
        options_frame = ttk.LabelFrame(self.root, text="Options", padding=10)
        options_frame.pack(fill="x", padx=10, pady=5)

        ttk.Radiobutton(options_frame, text="Full Page Screenshot", variable=self.mode_var, value="fullpage", command=self._toggle_gif_option).pack(anchor="w")
        ttk.Radiobutton(options_frame, text="Full Size (Viewport 1920x1080) Only", variable=self.mode_var, value="viewport", command=self._toggle_gif_option).pack(anchor="w")
        
        self.gif_check = ttk.Checkbutton(options_frame, text="Generate Animation (Scroll Effect)", variable=self.gif_var)
        self.gif_check.pack(anchor="w", padx=20)
        
        # Container for animation sub-options
        anim_options_frame = ttk.Frame(options_frame)
        anim_options_frame.pack(anchor="w", padx=40, pady=(0, 5))
        
        # Quality Selection
        ttk.Label(anim_options_frame, text="Quality:").pack(side="left", padx=(0,5))
        self.quality_var = tk.StringVar(value="720p")
        self.quality_combo = ttk.Combobox(anim_options_frame, textvariable=self.quality_var, state="readonly", width=12)
        self.quality_combo['values'] = ('1080p (High)', '720p (Medium)', '480p (Low)')
        self.quality_combo.pack(side="left", padx=(0, 15))
        self.quality_combo.set("720p (Medium)")

        # Format Selection
        ttk.Label(anim_options_frame, text="Format:").pack(side="left", padx=(0,5))
        self.format_var = tk.StringVar(value="WebP")
        self.format_combo = ttk.Combobox(anim_options_frame, textvariable=self.format_var, state="readonly", width=8)
        self.format_combo['values'] = ('WebP', 'GIF')
        self.format_combo.pack(side="left")
        self.format_combo.set("WebP") # Recommend WebP for size

        # Actions Frame
        action_frame = ttk.Frame(self.root, padding=10)
        action_frame.pack(fill="x")

        self.start_btn = ttk.Button(action_frame, text="Start Capture", command=self.start_capture)
        self.start_btn.pack(side="right")
        
        self.status_lbl = ttk.Label(action_frame, textvariable=self.status_var, relief="sunken", anchor="w")
        self.status_lbl.pack(side="left", fill="x", expand=True, padx=(0, 10))

    def _toggle_gif_option(self):
        if self.mode_var.get() == "fullpage":
            self.gif_check.config(state="normal")
            self.quality_combo.config(state="readonly")
            self.format_combo.config(state="readonly")
        else:
            self.gif_var.set(False)
            self.gif_check.config(state="disabled")
            self.quality_combo.config(state="disabled")
            self.format_combo.config(state="disabled")

    def log(self, message):
        self.status_var.set(message)
        self.root.update_idletasks()

    def start_capture(self):
        if self.is_running:
            return
        
        urls = self.url_text.get("1.0", tk.END).strip().split('\n')
        urls = [u.strip() for u in urls if u.strip()]
        
        if not urls:
            messagebox.showwarning("Warning", "Please enter at least one URL.")
            return

        self.is_running = True
        self.start_btn.config(state="disabled")
        
        # Run in separate thread to keep GUI responsive
        thread = threading.Thread(target=self._run_async_process, args=(urls,))
        thread.start()

    def _run_async_process(self, urls):
        try:
            asyncio.run(self.process_urls(urls))
            self.log("All tasks completed successfully!")
            messagebox.showinfo("Success", "All tasks completed successfully!")
        except Exception as e:
            self.log(f"Error: {str(e)}")
            messagebox.showerror("Error", str(e))
        finally:
            self.is_running = False
            self.root.after(0, lambda: self.start_btn.config(state="normal"))

    async def process_urls(self, urls):
        output_dir = "screenshots"
        os.makedirs(output_dir, exist_ok=True)
        
        quality_setting = self.quality_var.get()
        fmt = self.format_var.get()

        async with async_playwright() as p:
            # Added locale and permissions and extra headers to avoid bot detection/errors
            browser = await p.chromium.launch()
            context = await browser.new_context(
                viewport={"width": 1920, "height": 1080},
                locale="tr-TR",
                extra_http_headers={
                    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7"
                }
            )
            
            for url in urls:
                if not url.startswith('http'):
                    url = 'https://' + url

                try:
                    self.log(f"Navigating to {url}...")
                    page = await context.new_page()
                    await page.goto(url, wait_until="networkidle", timeout=60000) # Increased to 60s
                    
                    # Sanitize filename
                    safe_name = "".join([c for c in url.split('//')[-1] if c.isalnum() or c in ('-','_','.')]).rstrip()
                    if len(safe_name) > 50: safe_name = safe_name[:50]
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    base_filename = os.path.join(output_dir, f"{safe_name}_{timestamp}")

                    mode = self.mode_var.get()
                    
                    if mode == "viewport":
                        self.log(f"Capturing viewport for {url}...")
                        png_path = f"{base_filename}_viewport.png"
                        await page.screenshot(path=png_path)
                        
                    elif mode == "fullpage":
                        self.log(f"Scrolling to trigger lazy load for {url}...")
                        # Scroll down to bottom to trigger lazy loading/animations
                        await page.evaluate("""async () => {
                            await new Promise((resolve) => {
                                let totalHeight = 0;
                                let distance = 300;
                                let timer = setInterval(() => {
                                    let scrollHeight = document.body.scrollHeight;
                                    window.scrollBy(0, distance);
                                    totalHeight += distance;

                                    if(totalHeight >= scrollHeight){
                                        clearInterval(timer);
                                        resolve();
                                    }
                                }, 100);
                            });
                        }""")
                        
                        # Wait a bit after reaching bottom
                        await page.wait_for_timeout(1000)
                        
                        # Scroll back to top for the screenshot (some sites heavily rely on scroll position for visibility)
                        await page.evaluate("window.scrollTo(0, 0)")
                        await page.wait_for_timeout(1000) # Wait for header/top animations to reset/stabilize

                        self.log(f"Capturing full page for {url}...")
                        png_path = f"{base_filename}_fullpage.png"
                        await page.screenshot(path=png_path, full_page=True)

                        if self.gif_var.get():
                            ext = ".webp" if fmt == "WebP" else ".gif"
                            self.log(f"Generating {fmt} for {url} ({quality_setting})...")
                            # Run in executor to avoid blocking async loop heavily
                            await asyncio.to_thread(self.create_scrolling_animation, png_path, f"{base_filename}{ext}", quality_setting, fmt)

                    await page.close()
                    
                except Exception as e:
                    print(f"Failed to process {url}: {e}")
                    self.log(f"Error processing {url}: {str(e)[:50]}...")

            await browser.close()

    def create_scrolling_animation(self, png_path, output_path, quality="720p", fmt="WebP"):
        """
        Creates a scrolling animation (WebP or GIF) from a full-page screenshot.
        """
        try:
            with Image.open(png_path) as img:
                width, height = img.size
                viewport_height = 1080
                
                # Determine target size based on quality
                target_width = 1280
                if "1080p" in quality:
                    target_width = 1920
                elif "720p" in quality:
                    target_width = 1280
                elif "480p" in quality:
                    target_width = 854
                
                # Calculate scale factor
                scale = target_width / width
                target_height = int(height * scale)
                target_viewport_height = int(viewport_height * scale)

                if height <= viewport_height:
                    # Resize if needed even for static
                    if scale != 1.0:
                        img = img.resize((target_width, target_height), Image.Resampling.LANCZOS)
                    img.save(output_path)
                    print(f"Saved static image to {output_path}")
                    return
                
                if scale != 1.0:
                    print(f"Resizing source image to {target_width}x{target_height} for animation...")
                    # For WebP/GIF, converting to RGB/RGBA is often safer before resizing/saving if not already
                    if img.mode not in ('RGB', 'RGBA'):
                        img = img.convert('RGB')
                    img = img.resize((target_width, target_height), Image.Resampling.LANCZOS)
                
                width, height = img.size 
                viewport_height = target_viewport_height 

                frames = []
                y = 0
                step = int(25 * scale) 
                if step < 5: step = 5
                
                # Pre-calculate frames to avoid holding main image lock too long if possible, 
                # but cropping is fast.
                while y + viewport_height < height:
                    box = (0, y, width, y + viewport_height)
                    frame = img.crop(box)
                    frames.append(frame)
                    y += step
                
                # Add final frame
                box = (0, height - viewport_height, width, height)
                frames.append(img.crop(box))

                print(f"Saving {fmt} with {len(frames)} frames to {output_path}...")
                
                if fmt == "WebP":
                    frames[0].save(
                        output_path,
                        format='WEBP',
                        save_all=True,
                        append_images=frames[1:],
                        duration=50,
                        loop=0,
                        minimize_size=True, 
                        method=4, # 0=fast, 6=slowest/best. 4 is good balance.
                        quality=80 # Lossy compression quality (0-100)
                    )
                else:
                    # GIF
                    frames[0].save(
                        output_path,
                        save_all=True,
                        append_images=frames[1:],
                        optimize=True,
                        duration=50,
                        loop=0
                    )
                print(f"{fmt} saved successfully.")
                
        except Exception as e:
            print(f"Error creating animation: {e}")
            pass

if __name__ == "__main__":
    root = tk.Tk()
    app = WebsiteScreenshotApp(root)
    root.mainloop()
