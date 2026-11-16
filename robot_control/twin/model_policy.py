"""A SmolVLA model as a source of chunks of orders for the simulator (see rollout.ChunkScheduler).

The three simulated cameras are given to the model under the names it was trained with (camera1 = top view, camera2 = PC
camera, camera3 = low view); the state is the joint values; the random start of the flow matching can be scaled down
(`noise_scale`; automatic mode defaults to normal noise 1, with an optional target-proximity experiment).
"""

from __future__ import annotations

import time

import numpy as np

CAMERA_KEYS = {
    "dessus": "observation.images.camera1",
    "pc": "observation.images.camera2",
    "paysage": "observation.images.camera3",
}


def observation_to_batch(observation, device: str = "cpu", target=None) -> dict:
    """The dictionary of tensors a LeRobot policy takes: state, three RGB images in [0, 1], and the instruction.
    `target`: the four values of the target posture, appended to the state for a model trained with it (eq. 9)."""
    import torch

    state = np.asarray(observation.state, np.float32)[:6]
    if target is not None:
        state = np.concatenate([state, np.asarray(target, np.float32)])
    batch = {"observation.state": torch.tensor(state, dtype=torch.float32, device=device)[None]}
    for name, key in CAMERA_KEYS.items():
        rgb = np.ascontiguousarray(observation.images[name][:, :, ::-1])
        batch[key] = torch.from_numpy(rgb).permute(2, 0, 1).float().div(255.0)[None].to(device)
    batch["task"] = [observation.task]
    return batch


class SmolVLAChunks:
    """Calling it with an observation returns the next chunk of orders (chunk_size x 6, in LeRobot units)."""

    def __init__(self, model: str, device: str = "cuda", noise_scale: float = 1.0, seed: int = 0, near_noise_scale: float | None = None):
        import torch
        from lerobot.policies.factory import make_pre_post_processors
        from lerobot.policies.smolvla.configuration_smolvla import SmolVLAConfig
        from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy

        if device == "cuda" and not torch.cuda.is_available():
            device = "cpu"
        config = SmolVLAConfig.from_pretrained(model)
        config.device = device
        self.policy = SmolVLAPolicy.from_pretrained(model, config=config).eval()
        self.pre, self.post = make_pre_post_processors(
            self.policy.config, pretrained_path=model, preprocessor_overrides={"device_processor": {"device": device}})
        from robot_control.auto.noise import NoiseProfile

        self.noise_profile = NoiseProfile(noise_scale, near_noise_scale)
        self.device, self.noise_scale = device, noise_scale
        self.generator = torch.Generator(device=device)
        self.generator.manual_seed(seed)
        self.chunk_size = self.policy.config.chunk_size
        self.target = None   # set to the target posture for a model trained with it (state_size() == 10)

    def state_size(self) -> int:
        """How many state values the model was trained with (its normaliser's statistics)."""
        for step in getattr(self.pre, "steps", []):
            stats = getattr(step, "stats", None) or {}
            state = stats.get("observation.state") if isinstance(stats, dict) else None
            if state is not None and "mean" in state:
                return int(len(state["mean"]))
        return 6

    def __call__(self, observation) -> np.ndarray:
        import torch

        shape = (1, self.chunk_size, self.policy.config.max_action_dim)
        state = np.asarray(observation.state, float)[:6]
        if self.target is not None:
            state = np.concatenate([state, np.asarray(self.target, float)])
        scale = self.noise_profile.scale(state)
        noise = torch.randn(shape, device=self.device, generator=self.generator) * scale
        self.policy.reset()
        with torch.no_grad():
            batch = observation_to_batch(observation, self.device, self.target)
            chunk = self.policy.predict_action_chunk(self.pre(batch), noise=noise)
        return self.post(chunk)[0].float().cpu().numpy()[:, :6]

    def measure_latency(self, sim, repeats: int = 3) -> float:
        """Seconds the model takes to answer on this PC (median of a few calls on a rendered observation)."""
        from robot_control.twin.rollout import Observation

        observation = Observation(np.array([0.0, -105.0, 95.0, 65.0, 0.0, 0.5]), "Pick the circle", sim.render)
        self(observation)  # warm-up
        times = []
        for _ in range(repeats):
            start = time.perf_counter()
            self(observation)
            times.append(time.perf_counter() - start)
        return float(np.median(times))
