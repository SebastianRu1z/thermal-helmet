from ultralytics import YOLO
YOLO("mix_0.75.pt").train(data="mix3/data.yaml", epochs=5, imgsz=512, batch=16, freeze=5, workers=1, device="cpu",
    optimizer="AdamW", lr0=2e-4, lrf=.1, warmup_epochs=.3, mosaic=.3, close_mosaic=1, scale=.3, hsv_s=.4, hsv_v=.3,
    val=False, plots=False, project="runs", name="round3", exist_ok=True, verbose=False)
