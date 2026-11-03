#pragma once
#include <algorithm>
#include <map>
#include <memory>
#include <stdexcept>
#include <vector>

namespace shared {
// Storage-only containers. Sealing is explicit, outside world transactions.
// Readers see the original order/identity; closed records cannot be modified.
template<class T> class HistoryLog {
    struct Segment { std::size_t start; std::shared_ptr<const std::vector<T>> rows; };
    std::vector<Segment> segments_;
    std::vector<T> hot_;
    std::size_t sealed_=0;
public:
    std::size_t size() const noexcept { return sealed_+hot_.size(); }
    std::size_t sealed_size() const noexcept { return sealed_; }
    bool empty() const noexcept { return size()==0; }
    const T& at(std::size_t index) const {
        if(index>=sealed_)return hot_.at(index-sealed_);
        auto it=std::upper_bound(segments_.begin(),segments_.end(),index,
            [](std::size_t value,const Segment& segment){return value<segment.start;});
        --it;return it->rows->at(index-it->start);
    }
    const T& operator[](std::size_t index) const { return at(index); }
    void push_back(const T& value) { hot_.push_back(value); }
    void resize(std::size_t size) {
        if(size<sealed_ || size>this->size())throw std::logic_error("history suffix boundary");
        hot_.resize(size-sealed_);
    }
    void seal() {
        if(hot_.empty())return;
        // All potentially throwing allocations happen before publication.
        auto rows=std::make_shared<const std::vector<T>>(hot_);
        segments_.push_back({sealed_,std::move(rows)});
        sealed_+=hot_.size();hot_.clear();
    }
    void swap(HistoryLog& other) noexcept {
        segments_.swap(other.segments_);hot_.swap(other.hot_);std::swap(sealed_,other.sealed_);
    }
    struct iterator {
        const HistoryLog* owner; std::size_t index;
        const T& operator*() const { return owner->at(index); }
        iterator& operator++() { ++index;return *this; }
        bool operator==(const iterator&) const = default;
    };
    iterator begin() const { return {this,0}; }
    iterator end() const { return {this,size()}; }
};

template<class K,class V> class HistoryMap {
    using Map=std::map<K,V>;
    std::shared_ptr<const Map> cold_=std::make_shared<const Map>();
    Map hot_;
public:
    class iterator {
        const HistoryMap* owner_;
        typename Map::const_iterator cold_,hot_;
        bool use_cold() const {
            return cold_!=owner_->cold_->end() &&
                (hot_==owner_->hot_.end() || cold_->first<hot_->first);
        }
    public:
        iterator(const HistoryMap* owner,typename Map::const_iterator cold,typename Map::const_iterator hot):
            owner_(owner),cold_(cold),hot_(hot) {}
        const typename Map::value_type& operator*() const { return use_cold()?*cold_:*hot_; }
        const typename Map::value_type* operator->() const { return &**this; }
        iterator& operator++() { if(use_cold())++cold_;else ++hot_;return *this; }
        bool operator==(const iterator&) const = default;
    };
    std::size_t size() const noexcept { return cold_->size()+hot_.size(); }
    std::size_t sealed_size() const noexcept { return cold_->size(); }
    bool contains(const K& key) const { return hot_.contains(key)||cold_->contains(key); }
    const V& at(const K& key) const {
        if(auto it=hot_.find(key);it!=hot_.end())return it->second;
        return cold_->at(key);
    }
    iterator begin() const { return {this,cold_->begin(),hot_.begin()}; }
    iterator end() const { return {this,cold_->end(),hot_.end()}; }
    iterator find(const K& key) const {
        auto result=iterator(this,cold_->lower_bound(key),hot_.lower_bound(key));
        return result!=end() && result->first==key?result:end();
    }
    std::pair<iterator,bool> emplace(const K& key,const V& value) {
        if(contains(key))return {find(key),false};
        hot_.emplace(key,value);return {find(key),true};
    }
    std::size_t erase(const K& key) noexcept { return hot_.erase(key); }
    void seal() {
        if(hot_.empty())return;
        // The first vertical slice rebuilds the immutable lookup map only at
        // a seal, never at each transaction. A disk segment index is separate.
        auto next=std::make_shared<Map>(*cold_);
        next->insert(hot_.begin(),hot_.end());
        cold_=std::move(next);hot_.clear();
    }
    void swap(HistoryMap& other) noexcept { cold_.swap(other.cold_);hot_.swap(other.hot_); }
};
}
