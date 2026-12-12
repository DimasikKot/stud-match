export const NAV_ITEMS: {
  to: string;
  label: string;
  icon: string;
  adminOnly?: boolean;
}[] = [
  {
    to: "/distributions",
    label: "Распределения",
    icon: "account_tree_outlined",
  }, // + создание и запуск
  { to: "/projects", label: "Проекты", icon: "dashboard" }, // + создание и редактирование
  { to: "/teachers", label: "Преподаватели", icon: "group" }, // + создание и редактирование для админа
  { to: "/students", label: "Студенты", icon: "school" }, // + просмотр студентов
  {
    to: "/files",
    label: "Файлы студентов",
    icon: "folder_open",
    adminOnly: true,
  }, // + загрузка и удаление для админа
  {
    to: "/skills",
    label: "Навыки студентов",
    icon: "psychology",
    adminOnly: true,
  },
  { to: "/profile", label: "Профиль", icon: "person" }, // редактирование профиля
];

export function getComponentsAltClickPath(isAdmin: boolean, altKey: boolean) {
  return isAdmin && altKey ? "/components" : null;
}

export type HealthKey = "backend" | "postgres" | "redis" | "rustfs" | "kafka";

export const HEALTH_ITEMS: { key: HealthKey; label: string }[] = [
  { key: "backend", label: "Backend" },
  { key: "postgres", label: "Postgres" },
  { key: "redis", label: "Redis" },
  { key: "rustfs", label: "RustFS" },
  { key: "kafka", label: "Kafka" },
];
