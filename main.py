import os

os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "hide"

import pygame
from dataclasses import dataclass, field
from typing import *


def set_volume(vol: float):
    if vol < 0.0 or vol > 1.0:
        raise ValueError("volume out of range")

    from ctypes import POINTER, cast
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

    try:
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        volume.SetMasterVolumeLevelScalar(vol, None)
        volume.SetMute(0, None)
    except:
        pass


@dataclass
class Rigidbody:
    mass: float = field(default=1.0)
    restitution: float = field(default=0.5)
    friction: float = field(default=0.5)

    position: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2(0.0, 0.0))
    prev_position: pygame.Vector2 = field(
        default_factory=lambda: pygame.Vector2(0.0, 0.0)
    )
    inverse_mass: float = field(init=False)

    force: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2(0.0, 0.0))

    def __post_init__(self):
        self.inverse_mass = 1.0 / self.mass

    def set_velocity(self, vel: pygame.Vector2, dt: float):
        self.prev_position = self.prev_position - vel * dt

    def get_velocity(self, dt: float):
        return (self.position - self.prev_position) / dt

    def set_position(self, pos: pygame.Vector2, dt: float):
        vel = self.get_velocity(dt)
        self.position = pos
        self.prev_position = pos - vel * dt

    def get_position(self):
        return self.position

    def set_mass(self, mass: float):
        if mass < 1e-6:
            raise ValueError("mass out of range")

        self.mass = mass
        self.inverse_mass = 1.0 / mass

    def apply_force(self, force: pygame.Vector2, dt: float):
        self.force = self.force + force * dt

    def verlet_step(self, dt: float, damping: float = 0.001):
        acc = self.force * self.inverse_mass
        xy = self.position
        x0y0 = self.prev_position

        nxny = xy + (1.0 - damping) * (xy - x0y0) + acc * dt

        self.prev_position = xy
        self.position = nxny

        self.force = pygame.Vector2(0, 0)

    @staticmethod
    def compute_collision(
        body_a: "Rigidbody",
        body_b: "Rigidbody",
        contact_normal: pygame.Vector2,
        dt: float,
    ) -> Tuple[
        Tuple[pygame.Vector2, pygame.Vector2],
        Tuple[pygame.Vector2, pygame.Vector2],
    ]:
        lambd = body_a.inverse_mass + body_b.inverse_mass

        # print("lambda", lambd)

        if lambd < 1e-6:
            return

        n = contact_normal.normalize()
        vrel = body_a.get_velocity(dt) - body_b.get_velocity(dt)

        vn = n.dot(vrel)

        e = body_a.restitution * body_b.restitution
        mu = body_a.friction * body_b.friction

        jn = pygame.Vector2()
        jt = pygame.Vector2()

        # print("vn", vn)

        if vn > 0.0:
            jn_alpha = -(1.0 + e) * vn / lambd
            jn = n * jn_alpha

            vt_vec = vrel - n * vn

            if vt_vec.length_squared() > 1e-6:
                vt = vt_vec.normalize()

                vt = pygame.Vector2(vt.y, -vt.x)

                if vt.length_squared() > 1e-6:
                    jt_star = -vt.dot(vrel) / lambd
                    jt_max = mu * jn_alpha

                    # print("jt_star", jt_star)
                    # print("jt_max", jt_max)

                    jt_alpha = max(-jt_max, min(jt_star, jt_max))
                    jt = vt * jt_alpha

        j = jn + jt

        # print("jn", jn)
        # print("jt", jt)
        # print("j", j)

        v1p = body_a.get_velocity(dt) + j * body_a.inverse_mass
        v2p = body_b.get_velocity(dt) - j * body_b.inverse_mass

        f1 = j / dt
        f2 = j / dt * -1.0

        return (v1p, v2p), (f1, f2)

    @staticmethod
    def resolve(
        body_a: "Rigidbody",
        body_b: "Rigidbody",
        contact_normal: pygame.Vector2,
        depth: float,
        dt: float,
    ):
        if depth < 0.0:
            raise ValueError("depth out of range")

        lambd = body_a.inverse_mass + body_b.inverse_mass
        ta = body_a.inverse_mass / lambd
        tb = body_b.inverse_mass / lambd

        taxy = -contact_normal * ta * depth
        tbxy = contact_normal * tb * depth

        # print("taxy", taxy)
        # print("tbxy", tbxy)
        body_a.set_position(body_a.get_position() + taxy, dt)
        body_b.set_position(body_b.get_position() + tbxy, dt)


@dataclass
class Ball(Rigidbody):
    radius: float = field(default=10.0)
    color: Tuple[float, float, float] = field(default=(255, 255, 255))

    def draw(self, screen: pygame.Surface):
        pygame.draw.circle(screen, self.color, self.get_position(), self.radius)

    def collides_with_ball(
        self, other: "Ball"
    ) -> Optional[Tuple[pygame.Vector2, float]]:
        r = self.radius + other.radius
        r2 = r * r

        diff = other.get_position() - self.get_position()

        if diff.length_squared() > r2:
            return None

        norm = diff.length()
        depth = r - norm

        if depth <= 0:
            return None

        return diff / norm, depth


pygame.init()

pygame.mixer.init()

WIDTH = 1280
HEIGHT = 720

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("volume :3")

clock = pygame.time.Clock()

FPS = 60
DT = 1.0 / FPS

balls: List[Ball] = []

import random

for i in range(0, 100):
    balls.append(Ball(mass=10.0, radius=20.0, color=(255, 0, 0), restitution=0.4))
    balls[-1].set_position(
        pygame.Vector2(random.randrange(0, WIDTH), random.randrange(0, HEIGHT)), DT
    )

for i in range(0, 6):
    balls[i].radius = 50.0
    balls[i].restitution = 0.01
    balls[i].set_position(pygame.Vector2(((i + 0.5) / 6) * WIDTH, HEIGHT - 100), DT)
    balls[i].set_mass(float("inf"))

running = True
while running:

    clock.tick(FPS)

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    screen.fill((30, 30, 30))

    for ball in balls:
        ball.verlet_step(DT)

    for ball in balls:
        ball.apply_force(pygame.Vector2(0, 1000), DT)

    dtstep = DT / 1

    for i in range(1):
        for ball_a in balls:
            for ball_b in balls:
                # if id(ball_a) == id(balls[0]):
                #     continue

                if id(ball_a) == id(ball_b):
                    continue

                collision = ball_a.collides_with_ball(ball_b)
                if collision is not None:
                    normal, depth = collision

                    Rigidbody.resolve(ball_a, ball_b, normal, depth, dtstep)
                    (v1p, v2p), (f1, f2) = Rigidbody.compute_collision(
                        ball_a, ball_b, normal, dtstep
                    )

                    # ball_a.set_velocity(v1p, dtstep)
                    # ball_b.set_velocity(v2p, dtstep)

                    ball_a.apply_force(f1, dtstep)
                    ball_b.apply_force(f2, dtstep)

    for ball in balls:
        ball.draw(screen)

        ball.color = (255, 0, 0)

    for ball in balls:
        x, y = ball.get_position()
        if x < 0 or x > WIDTH or y < 0 or y > HEIGHT:
            ball.set_position(
                pygame.Vector2(random.randrange(0, WIDTH), random.randrange(0, HEIGHT)),
                DT,
            )
            ball.set_velocity(pygame.Vector2(0.0, 0.0), DT)

    # ball_b.apply_force(pygame.Vector2(0, 1000), DT)

    # ball_a.verlet_step(DT)
    # ball_b.verlet_step(DT)

    # collision = ball_a.collides_with_ball(ball_b)
    # if collision is not None:
    #     normal, depth = collision

    #     ball_b.color = (0, 0, 255)

    #     Rigidbody.resolve(ball_a, ball_b, normal, depth, DT)
    #     (v1p, v2p), (f1, f2) = Rigidbody.compute_collision(ball_a, ball_b, normal, DT)

    #     print("v1p", v1p)
    #     print("v2p", v2p)
    #     print("f1", f1)
    #     print("f2", f2)

    #     ball_a.set_velocity(v1p, DT)
    #     ball_b.set_velocity(v2p, DT)

    #     # ball_a.apply_force(f1, DT)
    #     # ball_b.apply_force(f2, DT)

    #     # import time

    #     # time.sleep(10)

    # else:
    #     ball_b.color = (0, 255, 0)

    # ball_a.draw(screen)
    # ball_b.draw(screen)

    # print(ball_b.get_velocity(DT))

    pygame.display.flip()

pygame.quit()
