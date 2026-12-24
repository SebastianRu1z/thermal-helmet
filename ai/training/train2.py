from ultralytics import YOLO
YOLO("yolo26n.pt").train(data="mix2/data.yaml", epochs=6, imgsz=512, batch=16, freeze=5, workers=1, device="cpu",
    optimizer="AdamW", lr0=3e-4, lrf=.1, warmup_epochs=.5, mosaic=.3, close_mosaic=2, scale=.3, hsv_s=.4, hsv_v=.3,
    val=False, plots=False, save_period=2, project="runs", name="round2", exist_ok=True, verbose=False)
