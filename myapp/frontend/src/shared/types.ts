export type User = {
  id: number;
  username: string;
  email: string;
  is_active: boolean;
  is_superuser: boolean;
  position_id?: number | null;
  position_name?: string | null;
};

export type Role = {
  id: number;
  name: string;
  description?: string | null;
  is_active: boolean;
  priority: number;
  permission_ids: number[];
  permission_names: string[];
};

export type Department = {
  id: number;
  name: string;
  code?: string | null;
  description?: string | null;
  parent_id?: number | null;
  sort_order: number;
  is_active: boolean;
};

export type Position = {
  id: number;
  name: string;
  code?: string | null;
  description?: string | null;
  department_id?: number | null;
  sort_order: number;
  is_active: boolean;
  role_ids: number[];
  role_names: string[];
};

export type Permission = {
  id: number;
  name: string;
  code: string;
  description?: string | null;
  module?: string | null;
  is_active: boolean;
};

export type Book = {
  id: number;
  title: string;
  author?: string | null;
  description?: string | null;
  cover_url?: string | null;
  is_published: boolean;
  sort_order: number;
  chapter_count?: number;
};

export type Chapter = {
  id: number;
  book_id: number;
  title: string;
  content?: string | null;
  sort_order: number;
  word_count: number;
};

export type BookDetail = Book & { chapters: Chapter[] };
