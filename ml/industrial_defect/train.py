import argparse
import copy
import os
import random
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
import torch.optim as optim
from sklearn.metrics import average_precision_score, roc_auc_score

from ml.industrial_defect.model import (
    IMG_H,
    IMG_W,
    MIN_AREA,
    UNetPyTorch,
    bce_dice_loss,
    consistency_weight,
    update_ema_variables,
)


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def find_dataset_root(data_dir: str) -> str:
    required = {"labeled_experiment", "unlabeled_experiment", "test"}
    for root, dirs, _ in os.walk(data_dir):
        if required <= set(dirs):
            return root
    raise FileNotFoundError(
        f"Dataset folders {sorted(required)} not found inside '{data_dir}'. "
        "Please extract KolektorSDD2.zip so those three subfolders exist."
    )


def load_folder(path: str, with_masks: bool = True):
    names = sorted(
        f for f in os.listdir(path) if f.endswith(".png") and not f.endswith("_GT.png")
    )
    if not names:
        raise ValueError(f"No .png images found in '{path}'.")

    images, masks = [], []
    for fname in names:
        fpath = os.path.join(path, fname)
        img = cv2.imread(fpath, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"Cannot read image '{fpath}'.")
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img = cv2.resize(img, (IMG_W, IMG_H), interpolation=cv2.INTER_AREA)
        images.append(img.transpose(2, 0, 1))
        if with_masks:
            mask_path = os.path.splitext(fpath)[0] + "_GT.png"
            if not os.path.exists(mask_path):
                raise FileNotFoundError(f"Missing ground-truth mask '{mask_path}'.")
            mask = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)
            if mask is None:
                raise ValueError(f"Cannot read mask '{mask_path}'.")
            mask = cv2.resize(mask, (IMG_W, IMG_H), interpolation=cv2.INTER_NEAREST)
            masks.append((mask > 0).astype(np.uint8)[None])

    x_tensor = torch.from_numpy(np.stack(images))
    y_tensor = torch.from_numpy(np.stack(masks)) if with_masks else None
    return x_tensor, y_tensor, names


def stratified_split(is_pos: np.ndarray, frac: float, seed: int):
    rng = np.random.RandomState(seed)
    pos, neg = np.where(is_pos)[0], np.where(~is_pos)[0]
    rng.shuffle(pos)
    rng.shuffle(neg)
    k_p, k_n = int(round(len(pos) * frac)), int(round(len(neg) * frac))
    val = np.concatenate([pos[:k_p], neg[:k_n]])
    train = np.concatenate([pos[k_p:], neg[k_n:]])
    return np.sort(train), np.sort(val)


def to_float(x_uint8: torch.Tensor) -> torch.Tensor:
    return x_uint8.float() / 255.0


def flips(x: torch.Tensor, m: torch.Tensor | None = None):
    batch = x.size(0)
    fh = (torch.rand(batch, device=x.device) < 0.5).view(batch, 1, 1, 1)
    fv = (torch.rand(batch, device=x.device) < 0.5).view(batch, 1, 1, 1)
    x = torch.where(fh, x.flip(3), x)
    x = torch.where(fv, x.flip(2), x)
    if m is not None:
        m = torch.where(fh, m.flip(3), m)
        m = torch.where(fv, m.flip(2), m)
    return x, m


def photometric(x: torch.Tensor, strength: float = 1.0) -> torch.Tensor:
    batch = x.size(0)
    gain = 1 + (torch.rand(batch, 1, 1, 1, device=x.device) - 0.5) * 0.6 * strength
    contrast = 1 + (torch.rand(batch, 1, 1, 1, device=x.device) - 0.5) * 0.6 * strength
    mean = x.mean(dim=(1, 2, 3), keepdim=True)
    x = ((x - mean) * contrast + mean) * gain + torch.randn_like(x) * 0.015 * strength
    return x.clamp(0, 1)


def cutout(x: torch.Tensor, max_frac: float = 0.25) -> torch.Tensor:
    out = x.clone()
    batch, _, height, width = x.shape
    for i in range(batch):
        h = random.randint(max(1, height // 16), max(1, int(height * max_frac)))
        w = random.randint(max(1, width // 16), max(1, int(width * max_frac)))
        y0 = random.randint(0, height - h)
        x0 = random.randint(0, width - w)
        out[i, :, y0 : y0 + h, x0 : x0 + w] = out[i].mean()
    return out


@torch.no_grad()
def predict_probs(model: torch.nn.Module, x_dev: torch.Tensor, device: torch.device, use_amp: bool, bs: int = 32):
    model.eval()
    out = []
    for i in range(0, len(x_dev), bs):
        with torch.autocast(device_type=device.type, dtype=torch.float16, enabled=use_amp):
            logits = model(to_float(x_dev[i : i + bs]))
        out.append(torch.sigmoid(logits.float()).half().cpu())
    return torch.cat(out)


def micro_dice(probs: torch.Tensor, gt: torch.Tensor, thr: float) -> float:
    tp = fp = fn = 0.0
    for i in range(0, len(probs), 64):
        pred = probs[i : i + 64].float() > thr
        g = gt[i : i + 64].bool()
        tp += (pred & g).sum().item()
        fp += (pred & ~g).sum().item()
        fn += (~pred & g).sum().item()
    return 2 * tp / max(2 * tp + fp + fn, 1)


def metrics_from_probs(probs: torch.Tensor, gt: torch.Tensor, thr: float = 0.5, pixel_ap: bool = False):
    n = len(probs)
    tp, fp, fn, score = torch.zeros(n), torch.zeros(n), torch.zeros(n), torch.zeros(n)
    for i in range(0, n, 64):
        p = probs[i : i + 64].float()
        pred = p > thr
        g = gt[i : i + 64].bool()
        tp[i : i + 64] = (pred & g).flatten(1).sum(1).float()
        fp[i : i + 64] = (pred & ~g).flatten(1).sum(1).float()
        fn[i : i + 64] = (~pred & g).flatten(1).sum(1).float()
        score[i : i + 64] = p.flatten(1).amax(1)

    has_def = gt.flatten(1).amax(1) > 0
    tp_s, fp_s, fn_s = tp.sum().item(), fp.sum().item(), fn.sum().item()
    out = {
        "Dice": 2 * tp_s / max(2 * tp_s + fp_s + fn_s, 1),
        "IoU": tp_s / max(tp_s + fp_s + fn_s, 1),
        "Precision": tp_s / max(tp_s + fp_s, 1),
        "Recall": tp_s / max(tp_s + fn_s, 1),
        "Dice_defective": ((2 * tp) / (2 * tp + fp + fn).clamp(min=1))[has_def].mean().item()
        if has_def.any()
        else float("nan"),
    }
    both = bool(has_def.any()) and bool((~has_def).any())
    out["Img_AUROC"] = roc_auc_score(has_def.numpy(), score.numpy()) if both else float("nan")
    out["Img_AP"] = average_precision_score(has_def.numpy(), score.numpy()) if has_def.any() else float("nan")
    out["FalseAlarm"] = ((tp + fp)[~has_def] >= MIN_AREA).float().mean().item() if (~has_def).any() else float("nan")
    if pixel_ap:
        gen = torch.Generator().manual_seed(0)
        idx = torch.randint(0, probs.numel(), (min(probs.numel(), 3_000_000),), generator=gen)
        gs = gt.flatten()[idx].numpy()
        ps = probs.flatten()[idx].float().numpy()
        out["Pixel_AP"] = average_precision_score(gs, ps) if gs.any() else float("nan")
    return out


def pick_threshold(p_val: torch.Tensor, g_val: torch.Tensor) -> float:
    grid = np.arange(0.1, 0.91, 0.05)
    scores = [micro_dice(p_val, g_val, float(t)) for t in grid]
    return float(grid[int(np.argmax(scores))])


def subsample_labeled(pos_train_pool: np.ndarray, n_labels: int | None, seed: int) -> np.ndarray:
    n_total = len(pos_train_pool)
    if n_labels is None or n_labels >= n_total:
        return np.arange(n_total)
    rng = np.random.RandomState(seed)
    pos, neg = np.where(pos_train_pool)[0], np.where(~pos_train_pool)[0]
    n_pos = int(np.clip(round(n_labels * len(pos) / n_total), 1, min(len(pos), n_labels - 1)))
    n_neg = n_labels - n_pos
    return np.sort(
        np.concatenate([rng.choice(pos, n_pos, replace=False), rng.choice(neg, n_neg, replace=False)])
    )


def train_one(method: str, seed: int, data_bundle: dict, args, device: torch.device, use_amp: bool):
    set_seed(seed)
    x_train_pool = data_bundle["x_train_pool"]
    y_train_pool = data_bundle["y_train_pool"]
    x_unl = data_bundle["x_unl"]
    x_val_d = data_bundle["x_val_d"]
    y_val_cpu = data_bundle["y_val_cpu"]
    x_test_d = data_bundle["x_test_d"]
    y_test_cpu = data_bundle["y_test_cpu"]
    pos_train_pool = data_bundle["pos_train_pool"]

    lab_idx_np = subsample_labeled(pos_train_pool, None, seed)
    lab_idx = torch.as_tensor(lab_idx_np, device=device)

    student = UNetPyTorch().to(device)
    teacher = None
    if method == "mean_teacher":
        teacher = copy.deepcopy(student).eval()
        for p in teacher.parameters():
            p.requires_grad_(False)

    opt = optim.Adam(student.parameters(), lr=args.lr)
    total_steps = args.epochs * args.steps_per_epoch
    sched = optim.lr_scheduler.CosineAnnealingLR(opt, T_max=total_steps)
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp) if hasattr(torch, "amp") else torch.cuda.amp.GradScaler(enabled=use_amp)

    tracked = {"student": student} if method == "supervised" else {"student": student, "teacher": teacher}
    best = {k: {"dice": -1.0, "epoch": 0, "state": None} for k in tracked}
    gstep = 0
    t0 = time.time()

    def fwd(model, x):
        with torch.autocast(device_type=device.type, dtype=torch.float16, enabled=use_amp):
            return model(x).float()

    for epoch in range(1, args.epochs + 1):
        student.train()
        w = consistency_weight(epoch, args.max_cons_weight, args.rampup_epochs) if method == "mean_teacher" else 0.0
        s_sup = s_cons = 0.0
        for _ in range(args.steps_per_epoch):
            j = lab_idx[torch.randint(len(lab_idx), (args.batch_lab,), device=device)]
            xl, yl = flips(to_float(x_train_pool[j]), y_train_pool[j].float())
            xl = photometric(xl, strength=0.5)
            loss = sup = bce_dice_loss(fwd(student, xl), yl)
            cons = torch.zeros((), device=device)
            if method == "mean_teacher":
                ju = torch.randint(len(x_unl), (args.batch_unl,), device=device)
                xu, _ = flips(to_float(x_unl[ju]))
                with torch.no_grad():
                    p_t = torch.sigmoid(fwd(teacher, xu))
                p_s = torch.sigmoid(fwd(student, cutout(photometric(xu, 1.0))))
                cons = F.mse_loss(p_s, p_t)
                loss = sup + w * cons

            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            sched.step()
            if method == "mean_teacher":
                update_ema_variables(student, teacher, args.ema_alpha, gstep)
            gstep += 1
            s_sup += sup.item()
            s_cons += cons.item()

        for k, m in tracked.items():
            d = micro_dice(predict_probs(m, x_val_d, device, use_amp), y_val_cpu, 0.5)
            if d > best[k]["dice"]:
                best[k] = {
                    "dice": d,
                    "epoch": epoch,
                    "state": {n: v.detach().cpu().clone() for n, v in m.state_dict().items()},
                }

        if epoch == 1 or epoch % 5 == 0 or epoch == args.epochs:
            print(
                f"[{method} | seed {seed}] epoch {epoch:2d}/{args.epochs} "
                f"sup={s_sup / args.steps_per_epoch:.4f} cons={s_cons / args.steps_per_epoch:.5f} "
                f"w={w:.2f} | {time.time() - t0:.1f}s"
            )

    names = {
        ("supervised", "student"): "Supervised baseline",
        ("mean_teacher", "student"): "Mean Teacher: student",
        ("mean_teacher", "teacher"): "Mean Teacher: teacher",
    }
    rows = []
    for k, m in tracked.items():
        label = names[(method, k)]
        p_last = predict_probs(m, x_test_d, device, use_amp)
        r = metrics_from_probs(p_last, y_test_cpu, 0.5, pixel_ap=True)
        rows.append({"seed": seed, "n_labels": len(lab_idx_np), "model": label, "protocol": "last@0.5", "thr": 0.5, "best_epoch": args.epochs, **r})

        tmp = UNetPyTorch().to(device)
        tmp.load_state_dict(best[k]["state"])
        thr = pick_threshold(predict_probs(tmp, x_val_d, device, use_amp), y_val_cpu)
        r_best = metrics_from_probs(predict_probs(tmp, x_test_d, device, use_amp), y_test_cpu, thr, pixel_ap=True)
        rows.append({"seed": seed, "n_labels": len(lab_idx_np), "model": label, "protocol": "val-selected", "thr": thr, "best_epoch": best[k]["epoch"], **r_best})
        del tmp

    return rows, tracked


def main():
    parser = argparse.ArgumentParser(description="Train KolektorSDD2 U-Net / Mean Teacher models.")
    parser.add_argument("--data-dir", required=True, help="Path to extracted KolektorSDD2 dataset directory.")
    parser.add_argument("--save-dir", default=str(Path(__file__).resolve().parent / "checkpoints"), help="Directory to save .pt checkpoints.")
    parser.add_argument("--method", choices=["supervised", "mean_teacher", "both"], default="both")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--steps-per-epoch", type=int, default=132)
    parser.add_argument("--batch-lab", type=int, default=16)
    parser.add_argument("--batch-unl", type=int, default=16)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--ema-alpha", type=float, default=0.99)
    parser.add_argument("--max-cons-weight", type=float, default=1.0)
    parser.add_argument("--rampup-epochs", type=int, default=5)
    parser.add_argument("--val-frac", type=float, default=0.2)
    parser.add_argument("--val-seed", type=int, default=123)
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    args = parser.parse_args()

    if args.smoke_test:
        args.epochs, args.steps_per_epoch, args.seeds = 2, 6, [0]

    device = torch.device("cuda" if (args.device == "auto" and torch.cuda.is_available()) or args.device == "cuda" else "cpu")
    use_amp = device.type == "cuda"
    print(f"Using device: {device} (AMP={use_amp})")

    root = find_dataset_root(args.data_dir)
    x_lab_all, y_lab_all, n_lab = load_folder(os.path.join(root, "labeled_experiment"), with_masks=True)
    x_unl, _, n_unl = load_folder(os.path.join(root, "unlabeled_experiment"), with_masks=False)
    x_test, y_test, n_test = load_folder(os.path.join(root, "test"), with_masks=True)

    assert not (set(n_lab) & set(n_test)) and not (set(n_unl) & set(n_test)) and not (set(n_lab) & set(n_unl)), "File name overlap detected across splits."

    pos_lab_all = (y_lab_all.flatten(1).amax(1) > 0).numpy()
    train_idx, val_idx = stratified_split(pos_lab_all, args.val_frac, args.val_seed)

    data_bundle = {
        "x_train_pool": x_lab_all[train_idx].to(device),
        "y_train_pool": y_lab_all[train_idx].to(device),
        "x_unl": x_unl.to(device),
        "x_val_d": x_lab_all[val_idx].to(device),
        "y_val_cpu": y_lab_all[val_idx].cpu(),
        "x_test_d": x_test.to(device),
        "y_test_cpu": y_test.cpu(),
        "pos_train_pool": pos_lab_all[train_idx],
    }

    os.makedirs(args.save_dir, exist_ok=True)
    methods = ["supervised", "mean_teacher"] if args.method == "both" else [args.method]
    all_rows = []

    for seed in args.seeds:
        for method in methods:
            rows, tracked = train_one(method, seed, data_bundle, args, device, use_amp)
            all_rows.extend(rows)
            if method == "supervised":
                torch.save(tracked["student"].state_dict(), os.path.join(args.save_dir, f"supervised_seed{seed}.pt"))
            else:
                torch.save(tracked["student"].state_dict(), os.path.join(args.save_dir, f"mt_student_seed{seed}.pt"))
                torch.save(tracked["teacher"].state_dict(), os.path.join(args.save_dir, f"mt_teacher_seed{seed}.pt"))

    results_df = pd.DataFrame(all_rows)
    results_path = os.path.join(args.save_dir, "main_results.csv")
    results_df.to_csv(results_path, index=False)
    print(f"Saved checkpoints and metrics to {args.save_dir}")


if __name__ == "__main__":
    main()
