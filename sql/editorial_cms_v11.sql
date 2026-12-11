-- Editorial CMS V1.1: private drafts only, no publication privileges.
begin;
create schema presssport_cms_private;
revoke all on schema presssport_cms_private from public, anon, authenticated;
grant usage on schema presssport_cms_private to authenticated;

create function presssport_cms_private.is_verified_admin()
returns boolean language sql stable security definer set search_path = ''
as $$
 select exists (
   select 1 from auth.users u
   join presssport_internal.admin_allowlist a on a.email=lower(u.email)
   where u.id=(select auth.uid()) and u.email_confirmed_at is not null
 );
$$;
revoke all on function presssport_cms_private.is_verified_admin() from public, anon, authenticated;
grant execute on function presssport_cms_private.is_verified_admin() to authenticated;

create table public.presssport_site_article_drafts (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null default auth.uid() references auth.users(id),
 slug text not null unique check (length(slug) between 1 and 120 and slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
 title text not null check(length(btrim(title)) between 1 and 180),
 description text not null default '' check(length(description)<=320),
 category text not null default 'Media' check(length(category)<=60),
 author text not null default 'Paolo Savio' check(length(author)<=100),
 date date not null default current_date,
 body text not null default '' check(length(body)<=60000),
 tags text not null default '' check(length(tags)<=250),
 cover text not null default '' check(length(cover)<=250 and (cover='' or (cover ~* '^assets/[a-z0-9_/-]+\.(jpg|jpeg|png|webp)$' and cover not like '%..%'))),
 cover_alt text not null default '' check(length(cover_alt)<=250),
 credit text not null default '' check(length(credit)<=250),
 revision bigint not null default 1,
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);
alter table public.presssport_site_article_drafts enable row level security;
revoke all on public.presssport_site_article_drafts from public, anon, authenticated;
grant select on public.presssport_site_article_drafts to authenticated;
grant insert (slug,title,description,category,author,date,body,tags,cover,cover_alt,credit)
 on public.presssport_site_article_drafts to authenticated;
grant update (slug,title,description,category,author,date,body,tags,cover,cover_alt,credit)
 on public.presssport_site_article_drafts to authenticated;
create policy cms_read on public.presssport_site_article_drafts for select to authenticated
 using (owner_id=(select auth.uid()) and (select presssport_cms_private.is_verified_admin()));
create policy cms_insert on public.presssport_site_article_drafts for insert to authenticated
 with check (owner_id=(select auth.uid()) and (select presssport_cms_private.is_verified_admin()));
create policy cms_update on public.presssport_site_article_drafts for update to authenticated
 using (owner_id=(select auth.uid()) and (select presssport_cms_private.is_verified_admin()))
 with check (owner_id=(select auth.uid()) and (select presssport_cms_private.is_verified_admin()));
create function presssport_cms_private.bump_revision() returns trigger
 language plpgsql set search_path = '' as $$
begin
 new.revision=old.revision+1;
 new.updated_at=now();
 return new;
end;
$$;
revoke all on function presssport_cms_private.bump_revision() from public, anon, authenticated;
create trigger cms_bump_revision before update on public.presssport_site_article_drafts
 for each row execute function presssport_cms_private.bump_revision();
commit;
