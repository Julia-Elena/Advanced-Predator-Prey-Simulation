import pygame
import random
import math
import matplotlib.pyplot as plt

# Screen dimensions
WIDTH, HEIGHT = 800, 600

# Colors
BACKGROUND_COLOR = (30, 30, 30)
QUIT_COLOR = (200, 200, 200)
PREY_COLOR = (0, 255, 0)
PREDATOR_COLOR = (255, 0, 0)
FOOD_COLOR = (255, 200, 50)
OBSTACLE_COLOR = (200, 0, 160)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Predator-Prey Simulation")
clock = pygame.time.Clock()

MAX_ENERGY = 60
MAX_PREDATOR_SPEED = 2

history = {
    "time": [],
    "prey_count": [],
    "predator_count": [],
    "prey_births": [],
    "predator_births": []
}

birth_events = {
    "prey": [],
    "predator": []
}

simulation_time = 0

class Prey:
    def __init__(self, position=None):
        if position is None:
            self.position = pygame.math.Vector2(random.uniform(0, WIDTH), random.uniform(0, HEIGHT))
        else:
            self.position = position

        self.velocity = pygame.math.Vector2(random.uniform(-1, 1), random.uniform(-1, 1)).normalize()
        self.base_speed = 2
        self.speed = self.base_speed
        self.vision_radius = 50  # New attribute
        self.trail = []
        self.energy = MAX_ENERGY
        self.reproduct_time = 5
        self.partner = None
        self.is_reproducing = False
        self.cooldown = 10

        # Parameters for flocking
        self.separation_distance = 20
        self.alignment_distance = 40
        self.cohesion_distance = 40
        self.separation_weight = 1.2
        self.alignment_weight = 1.0
        self.cohesion_weight = 1.0
        self.max_speed = 3
        self.max_force = 0.05

    def separation(self, preys):

        steer = pygame.math.Vector2(0, 0)
        count = 0

        for other in preys:
            if other is self:
                continue

            distance = self.position.distance_to(other.position)
            if 0 < distance < self.separation_distance:
                diff = self.position - other.position
                if distance > 0:  # Avoid division by zero
                    diff = diff.normalize() / distance  # Weight by distance
                steer += diff
                count += 1

        if count > 0:
            steer /= count
            if steer.length() > 0:
                steer = steer.normalize() * self.max_speed
                steer -= self.velocity
                # Limit steer force
                if steer.length() > self.max_force:
                    steer = steer.normalize() * self.max_force

        return steer

    def alignment(self, preys):

        avg_velocity = pygame.math.Vector2(0, 0)
        count = 0

        for other in preys:
            if other is self:
                continue

            distance = self.position.distance_to(other.position)
            if 0 < distance < self.alignment_distance:
                avg_velocity += other.velocity
                count += 1

        if count > 0:
            avg_velocity /= count
            if avg_velocity.length() > 0:
                avg_velocity = avg_velocity.normalize() * self.max_speed
                steer =  avg_velocity - self.velocity

                if steer.length() > self.max_force:
                    steer = steer.normalize() * self.max_force
                return steer

        return pygame.math.Vector2(0, 0)

    def cohesion(self, preys):

        center_of_mass = pygame.math.Vector2(0, 0)
        count = 0

        for other in preys:
            if other is self:
                continue

            distance = self.position.distance_to(other.position)
            if 0 < distance < self.cohesion_distance:
                center_of_mass += other.position
                count += 1

        if count > 0:
            center_of_mass /= count
            desired_velocity = center_of_mass - self.position
            if desired_velocity.length() > 0:
                desired_velocity = desired_velocity.normalize() * self.max_speed
                steer = desired_velocity - self.velocity

                if steer.length() > self.max_force:
                    steer = steer.normalize() * self.max_force
                return steer

        return pygame.math.Vector2(0, 0)

    def apply_flocking(self, preys):

        sep = self.separation(preys) * self.separation_weight
        ali = self.alignment(preys) * self.alignment_weight
        coh = self.cohesion(preys) * self.cohesion_weight

        # Apply the steering forces
        self.velocity += sep + ali + coh

        # Limit speed
        if self.velocity.length() > self.speed:
            self.velocity = self.velocity.normalize() * self.speed

    def avoid_obstacles(self, obstacles, avoid_distance=60, force_strength=0.1):
        steer = pygame.math.Vector2(0, 0)

        for obs in obstacles:
            vec = self.position - obs.position
            dist = vec.length() - obs.radius

            if dist < avoid_distance:
                if vec.length() != 0:
                    repulse = vec.normalize() * (avoid_distance - dist)
                    steer += repulse

        if steer.length() > 0:
            steer = steer.normalize() * force_strength
            self.velocity += steer

    def update(self, preys, predators, foods, obstacles):

        if self.cooldown > 0 and not self.is_reproducing:
            self.cooldown -= 1 / 60

        # Flee from predators
        nearest_predator = None
        min_distance = self.vision_radius  # Only consider predators within vision radius

        for predator in predators:
            distance = self.position.distance_to(predator.position)
            if distance < min_distance:
                min_distance = distance
                nearest_predator = predator

        # Apply flocking behaviors
        if not self.is_reproducing and not nearest_predator:
            self.apply_flocking(preys)

        if nearest_predator:
            # Flee from the nearest predator
            flee_direction = (self.position - nearest_predator.position).normalize()
            self.velocity = flee_direction

        # Go eat
        if self.energy < 41:
            nearest_food = None
            min_distance = self.vision_radius

            for food in foods[:]:
                distance = self.position.distance_to(food.position)
                if distance < min_distance:
                    min_distance = distance
                    nearest_food = food

            if nearest_food:
                go_to_eat = (nearest_food.position - self.position).normalize()
                self.velocity = go_to_eat

                if self.position.distance_to(nearest_food.position) < 6:
                    foods.remove(nearest_food)
                    if self.energy < MAX_ENERGY:
                        self.energy += 10


            # Bounce off edges
            if self.position.x < 0 or self.position.x > WIDTH:
                self.velocity.x *= -1
            if self.position.y < 0 or self.position.y > HEIGHT:
                self.velocity.y *= -1

            self.position.x = max(0, min(self.position.x, WIDTH))
            self.position.y = max(0, min(self.position.y, HEIGHT))

            self.energy -= (1 / 60)

        if self.is_reproducing and self.partner in preys:

            # Distance they should maintain
            desired_dist = 10

            vec = self.partner.position - self.position
            dist = vec.length()

            if dist > desired_dist:
                move = vec.normalize() * 0.8
                self.velocity = move
            else:
                self.velocity = pygame.math.Vector2(0, 0)

            # Reproduction countdown
            self.reproduct_time -= 1 / 60

            if self.reproduct_time <= 0:
                # Create baby
                baby = Prey()
                baby.position = (self.position + self.partner.position) / 2
                baby.position.x = max(0, min(baby.position.x, WIDTH))
                baby.position.y = max(0, min(baby.position.y, HEIGHT))
                preys.append(baby)
                birth_events["prey"].append(simulation_time)

                self.is_reproducing = False
                self.partner.is_reproducing = False

                self.reproduct_time = 5
                self.partner.reproduct_time = 5

                self.cooldown = 10
                self.partner.cooldown = 10

                # Push apart so they don't re-trigger mating
                push = (self.position - self.partner.position)
                if push.length() == 0:
                    push = pygame.math.Vector2(random.uniform(-1, 1), random.uniform(-1, 1))
                push = push.normalize() * 15

                # Ensure position stays within bounds after
                if self.position.x < 0 or self.position.x > WIDTH:
                    self.velocity.x *= -1
                if self.position.y < 0 or self.position.y > HEIGHT:
                    self.velocity.y *= -1

                self.position.x = max(0, min(self.position.x, WIDTH))
                self.position.y = max(0, min(self.position.y, HEIGHT))
                self.partner.position.x = max(0, min(self.partner.position.x, WIDTH))
                self.partner.position.y = max(0, min(self.partner.position.y, HEIGHT))

                self.position += push
                self.partner.position -= push

                # Resume normal movement
                self.velocity = pygame.math.Vector2(random.uniform(-1, 1), random.uniform(-1, 1)).normalize()
                self.partner.velocity = pygame.math.Vector2(random.uniform(-1, 1), random.uniform(-1, 1)).normalize()

                # Remove link
                self.partner.partner = None
                self.partner = None

            self.energy -= (1 / 60)

        if self.energy >= 50 and not self.is_reproducing:

            nearest_buddy = None
            min_distance = self.vision_radius

            for buddy in preys:
                if buddy is self or buddy.is_reproducing or buddy.cooldown > 0:
                    continue

                distance = self.position.distance_to(buddy.position)
                if distance < min_distance:
                    min_distance = distance
                    nearest_buddy = buddy

            if nearest_buddy:
                direction = (nearest_buddy.position - self.position).normalize()
                self.velocity = self.velocity * 0.5 + direction * 0.5
                self.velocity = self.velocity.normalize() * self.speed

                if self.position.distance_to(nearest_buddy.position) < 10:
                    self.is_reproducing = True
                    nearest_buddy.is_reproducing = True

                    self.partner = nearest_buddy
                    nearest_buddy.partner = self

                    self.velocity = pygame.math.Vector2(0, 0)
                    nearest_buddy.velocity = pygame.math.Vector2(0, 0)

        self.avoid_obstacles(obstacle_list)

        self.position += self.velocity * self.speed

        if self.position.x < 0 or self.position.x > WIDTH:
            self.velocity.x *= -1
        if self.position.y < 0 or self.position.y > HEIGHT:
            self.velocity.y *= -1

        self.position.x = max(0, min(self.position.x, WIDTH))
        self.position.y = max(0, min(self.position.y, HEIGHT))

        self.trail.append(self.position.copy())
        if len(self.trail) > 10:
            self.trail.pop(0)

        self.energy -= (1 / 60)

    def draw(self):
        # Draw trail
        if not self.is_reproducing and len(self.trail) > 1:
            pygame.draw.lines(screen, PREY_COLOR, False, [(int(p.x), int(p.y)) for p in self.trail], 1)
        pygame.draw.circle(screen, PREY_COLOR, (int(self.position.x), int(self.position.y)), 4)


class Predator:
    def __init__(self):
        self.position = pygame.math.Vector2(random.uniform(0, WIDTH), random.uniform(0, HEIGHT))
        angle = random.uniform(0, 2 * math.pi)
        self.velocity = pygame.math.Vector2(math.cos(angle), math.sin(angle))
        self.speed = MAX_PREDATOR_SPEED
        self.trail = []
        self.energy = MAX_ENERGY
        self.hunted_prey = None
        self.reproduct_time = 7
        self.partner = None
        self.is_reproducing = False
        self.cooldown = 10

    def avoid_obstacles(self, obstacles, avoid_distance=60, force_strength=0.1):
        steer = pygame.math.Vector2(0, 0)

        for obs in obstacles:
            vec = self.position - obs.position
            dist = vec.length() - obs.radius

            if dist < avoid_distance:
                if vec.length() != 0:
                    repulse = vec.normalize() * (avoid_distance - dist)
                    steer += repulse

        if steer.length() > 0:
            steer = steer.normalize() * force_strength
            self.velocity += steer

    def update(self, prey_list, predator_list, obstacle_list):

        if self.cooldown > 0 and not self.is_reproducing:
            self.cooldown -= 1 / 60

        taken_preys = {p.hunted_prey for p in predator_list if p.hunted_prey is not None and p is not self}
        available_prey = [prey for prey in prey_list if prey not in taken_preys]

        # Simple hunting behavior: move towards the nearest prey
        if available_prey and self.energy < 55 and not self.is_reproducing:
            self.hunted_prey = min(available_prey, key=lambda prey: self.position.distance_to(prey.position))
            direction = (self.hunted_prey.position - self.position).normalize()
            self.velocity = direction

            self.position += self.velocity * self.speed
        else:
            # Random movement if no prey
            self.hunted_prey = None
            self.position += self.velocity * self.speed

        # Reproduction
        if self.is_reproducing and self.partner in predator_list:

            # Distance they should maintain (side-by-side, not overlapping)
            desired_dist = 10

            vec = self.partner.position - self.position
            dist = vec.length()

            if dist > desired_dist:
                move = vec.normalize() * 0.8
                self.velocity = move
                self.position += self.velocity
            else:
                self.velocity = pygame.math.Vector2(0, 0)

            # Reproduction countdown
            self.reproduct_time -= 1 / 60

            if self.reproduct_time <= 0:
                # Create baby
                baby = Predator()
                baby.position = (self.position + self.partner.position) / 2
                baby.position.x = max(0, min(baby.position.x, WIDTH))
                baby.position.y = max(0, min(baby.position.y, HEIGHT))
                predator_list.append(baby)
                birth_events["predator"].append(simulation_time)

                self.is_reproducing = False
                self.partner.is_reproducing = False

                self.reproduct_time = 7
                self.partner.reproduct_time = 7

                self.cooldown = 10
                self.partner.cooldown = 10

                # Push apart so they don't re-trigger mating
                push = (self.position - self.partner.position)
                if push.length() == 0:
                    push = pygame.math.Vector2(random.uniform(-1, 1), random.uniform(-1, 1))
                push = push.normalize() * 15

                # Ensure position stays within bounds after
                if self.position.x < 0 or self.position.x > WIDTH:
                    self.velocity.x *= -1
                if self.position.y < 0 or self.position.y > HEIGHT:
                    self.velocity.y *= -1

                self.position.x = max(0, min(self.position.x, WIDTH))
                self.position.y = max(0, min(self.position.y, HEIGHT))
                self.partner.position.x = max(0, min(self.partner.position.x, WIDTH))
                self.partner.position.y = max(0, min(self.partner.position.y, HEIGHT))

                self.position += push
                self.partner.position -= push

                # Resume normal movement
                self.velocity = pygame.math.Vector2(random.uniform(-1, 1), random.uniform(-1, 1)).normalize()
                self.partner.velocity = pygame.math.Vector2(random.uniform(-1, 1), random.uniform(-1, 1)).normalize()

                # Remove link
                self.partner.partner = None
                self.partner = None

            self.trail.append(self.position.copy())
            if len(self.trail) > 10:
                self.trail.pop(0)

            self.energy -= (1 / 30)

            return

        if self.energy > 50 and not self.is_reproducing:
            nearest_buddy = None
            min_distance = 500

            for buddy in predator_list:
                if buddy is self or buddy.is_reproducing or buddy.cooldown > 0:
                    continue

                distance = self.position.distance_to(buddy.position)
                if distance < min_distance:
                    min_distance = distance
                    nearest_buddy = buddy

            if nearest_buddy:
                if self.position.distance_to(nearest_buddy.position) < 10:
                    self.is_reproducing = True
                    nearest_buddy.is_reproducing = True

                    self.partner = nearest_buddy
                    nearest_buddy.partner = self

                    self.velocity = pygame.math.Vector2(0, 0)
                    nearest_buddy.velocity = pygame.math.Vector2(0, 0)
                else:
                    direction = (nearest_buddy.position - self.position).normalize()
                    self.velocity = direction

        # If predator is idle and velocity is zero → resume random wandering
        if self.velocity.length_squared() == 0 and not self.is_reproducing:
            angle = random.uniform(0, 2 * math.pi)
            self.velocity = pygame.math.Vector2(math.cos(angle), math.sin(angle))

        self.avoid_obstacles(obstacle_list)

        if self.velocity.length() != 0:
            self.velocity = self.velocity.normalize()

        if self.velocity.length() > MAX_PREDATOR_SPEED:
            self.velocity = self.velocity.normalize() * MAX_PREDATOR_SPEED

        self.position += self.velocity * self.speed

        # Bounce off the edges
        if self.position.x < 0 or self.position.x > WIDTH:
            self.velocity.x *= -1
        if self.position.y < 0 or self.position.y > HEIGHT:
            self.velocity.y *= -1

        # Keep position within bounds
        self.position.x = max(0, min(self.position.x, WIDTH))
        self.position.y = max(0, min(self.position.y, HEIGHT))

        # Update trail
        self.trail.append(self.position.copy())
        if len(self.trail) > 10:
            self.trail.pop(0)

        self.energy -= (1 / 30)

    def draw(self):

        angle = self.velocity.angle_to(pygame.math.Vector2(1, 0))

        # Define the triangle points relative to the origin, pointing right
        point_list = [
            pygame.math.Vector2(10, 0),  # Tip of the triangle
            pygame.math.Vector2(-5, -5),  # Bottom left
            pygame.math.Vector2(-5, 5),  # Bottom right
        ]

        # Rotate the points and translate to the predator's position
        rotated_point_list = [self.position + p.rotate(-angle) for p in point_list]

        # Draw the predator as a triangle
        pygame.draw.polygon(screen, PREDATOR_COLOR, rotated_point_list)

        # Draw trail
        if len(self.trail) > 1:
            pygame.draw.lines(screen, PREDATOR_COLOR, False, [(int(p.x), int(p.y)) for p in self.trail], 1)

class Food:
    def __init__(self):
        self.position = pygame.math.Vector2(random.uniform(0, WIDTH), random.uniform(0, HEIGHT))

    def draw(self):
        pygame.draw.circle(screen, FOOD_COLOR, (int(self.position.x), int(self.position.y)), 4)

class Obstacle:
    def __init__(self):
        self.position = pygame.math.Vector2(random.uniform(15, WIDTH), random.uniform(15, HEIGHT))
        self.random_w = random.randint(15, 55)
        self.random_h = random.randint(15, 55)
        self.radius = max(self.random_w, self.random_h) / 2

    def draw(self):
        pygame.draw.rect(screen, OBSTACLE_COLOR, (int(self.position.x - self.random_w), int(self.position.y - self.random_h), self.random_w, self.random_h))


def draw_legend():
    font = pygame.font.SysFont(None, 20)
    quit_text = font.render('Press q to quit', True, QUIT_COLOR)
    prey_text = font.render('Prey (Green Circle) - Press P to add', True, PREY_COLOR)
    predator_text = font.render('Predator (Red Triangle) - Press K to add', True, PREDATOR_COLOR)
    food_text = font.render('Food (Orange Circle) - Press F to add', True, FOOD_COLOR)
    obstacle_text = font.render('Obstacle (Purple Rectangle) - Press O to add', True, OBSTACLE_COLOR)

    screen.blit(quit_text, (10, 10))
    screen.blit(prey_text, (10, 25))
    screen.blit(predator_text, (10, 40))
    screen.blit(food_text, (10, 55))
    screen.blit(obstacle_text, (10, 70))


def draw_stats():
    font = pygame.font.SysFont(None, 21)
    prey_count_text = font.render(f'Prey Count: {len(prey_list)}', True, (200, 200, 200))
    predator_count_text = font.render(f'Predator Count: {len(predator_list)}', True, (200, 200, 200))
    screen.blit(prey_count_text, (WIDTH - 130, 10))
    screen.blit(predator_count_text, (WIDTH - 130, 25))


# Create lists of prey, predators and food
prey_list = [Prey() for _ in range(150)]
predator_list = [Predator() for _ in range(5)]
food_list = [Food() for _ in range(25)]
obstacle_list = [Obstacle() for _ in range(10)]

running = True
while running:
    clock.tick(60)  # Limit to 60 FPS
    screen.fill(BACKGROUND_COLOR)

    simulation_time += 1

    history["time"].append(simulation_time)
    history["prey_count"].append(len(prey_list))
    history["predator_count"].append(len(predator_list))
    history["prey_births"].append(len(birth_events["prey"]))
    history["predator_births"].append(len(birth_events["predator"]))

    # Event handling
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
            # Add prey with 'P' key
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_p:
                prey_list.append(Prey())
            # Add predator with 'O' key
            elif event.key == pygame.K_k:
                predator_list.append(Predator())
            elif event.key == pygame.K_q:
                running = False
                plt.figure(figsize=(10, 5))
                plt.plot(history["time"], history["prey_count"], label="Prey Population")
                plt.plot(history["time"], history["predator_count"], label="Predator Population")
                plt.title("Population Over Time")
                plt.xlabel("Time (frames)")
                plt.ylabel("Population")
                plt.legend()
                plt.show()

                plt.figure(figsize=(10, 5))
                plt.hist(birth_events["prey"], bins=40, alpha=0.6, label="Prey Births")
                plt.hist(birth_events["predator"], bins=40, alpha=0.6, label="Predator Births")
                plt.title("Birth Events Over Time")
                plt.xlabel("Time (frames)")
                plt.ylabel("Birth Count")
                plt.legend()
                plt.show()
            elif event.key == pygame.K_f:
                food_list.append(Food())
            elif event.key == pygame.K_o:
                obstacle_list.append(Obstacle())

    # Update and draw prey
    for prey in prey_list[:]:
        prey.update(prey_list, predator_list, food_list, obstacle_list)
        prey.draw()

    # Update and draw predators
    for predator in predator_list:
        predator.update(prey_list, predator_list, obstacle_list)
        predator.draw()

    # Update food
    if len(food_list) < 25:
        food_list.append(Food())

    for food in food_list[:]:
        food.draw()

    for obstacle in obstacle_list[:]:
        obstacle.draw()

    # Collision detection
    for predator in predator_list:
        for prey in prey_list[:]:
            if predator.position.distance_to(prey.position) < 6:
                prey_list.remove(prey)
                if predator.energy < MAX_ENERGY:
                    predator.energy += 5

    # Die
    for predator in predator_list:
        if predator.energy < 1:
            predator_list.remove(predator)

    for prey in prey_list[:]:
        if prey.energy < 1:
            prey_list.remove(prey)

    # Update the display
    draw_stats()
    draw_legend()
    pygame.display.flip()

pygame.quit()